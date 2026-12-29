// Offline, message-only harness for the stock PolyTrack 0.6.3 verification worker.
// No browser client, network API, search, savestate or worker source rewrite.
// stdin is a batch of private recordings. stdout contains only ordered verdicts.
"use strict";
const {GLib} = imports.gi;
const GJS = imports.system;
const decoder = new TextDecoder("utf-8", {fatal: true});

function requireValue(condition, reason) {
    if (!condition) throw new Error(reason);
}

function bytes(path) {
    const [ok, data] = GLib.file_get_contents(path);
    requireValue(ok, "Cannot load local input");
    return data;
}

function typed(value) {
    if (Array.isArray(value)) return value.map(typed);
    if (value && typeof value === "object") {
        if (value.__f32 !== undefined) {
            const a = GLib.base64_decode(value.__f32);
            return new Float32Array(a.buffer.slice(a.byteOffset, a.byteOffset + a.length));
        }
        return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, typed(v)]));
    }
    return value;
}

function b64ToString(s) {
    const a = GLib.base64_decode(s.padEnd(4 * Math.ceil(s.length / 4), "="));
    let out = "";
    for (let i = 0; i < a.length; i += 8192)
        out += String.fromCharCode(...a.subarray(i, i + 8192));
    return out;
}

const loop = GLib.MainLoop.new(null, false);
const [folder, name] = ARGV;
requireValue(/^(summer|winter|desert)-[1-7]$/.test(name), "Unknown track name");
const filepath = file => GLib.build_filenamev([folder, file]);
const jsonFile = file => typed(JSON.parse(decoder.decode(bytes(filepath(file)))));
const initMessage = jsonFile("init.json");
const track = jsonFile("tracks/" + name + ".json");
const requests = JSON.parse(decoder.decode(bytes("/dev/stdin")));
requireValue(initMessage.messageType === 0 && !initMessage.isRealtime, "Bad initialization");
requireValue(requests.length > 0, "No requests");
const values = [];
const prefix = "file:///offline/";
let outstanding = null;
let done = false;
let sentAt = 0;

function send(data) {
    const response = globalThis.onmessage({data});
    response?.catch?.(e => {
        printerr(e.name, e.message, e.stack);
        loop.quit();
    });
}

function allowed(url, file) {
    requireValue(String(url) === file || String(url) === prefix + file || String(url) === "./" + file,
        "Unexpected worker asset " + String(url));
}

function pollBatch() {
    // A single GLib source drives the entire batch. Never issue the next
    // request until the previous one has supplied a Boolean response.
    if (outstanding !== null) {
        if (GLib.get_monotonic_time() - sentAt > 20000000) {
            printerr("Timed out awaiting response", outstanding);
            loop.quit();
            return GLib.SOURCE_REMOVE;
        }
        return GLib.SOURCE_CONTINUE;
    }
    // Keep synchronous replies in the same JS invocation. Re-enter GLib
    // only while asynchronous module initialization is still underway.
    while (values.length < requests.length) {
        dispatch(values.length);
        if (outstanding !== null) return GLib.SOURCE_CONTINUE;
    }
    done = true;
    loop.quit();
    return GLib.SOURCE_REMOVE;
}

function dispatch(i) {
    const {recording, target} = requests[i];
    requireValue(typeof recording === "string" && Number.isInteger(target) && target > 0, "Bad request");
    outstanding = 1000 + i;
    sentAt = GLib.get_monotonic_time();
    send({
        messageType: 1, carId: outstanding, trackData: track.trackData,
        carRecording: recording, mountainVertices: track.mountainVertices,
        mountainOffset: track.mountainOffset, targetFrames: target,
    });
}

Object.assign(globalThis, {
    self: globalThis,
    onmessage: null,
    location: {href: prefix + "simulation_worker.bundle.js"},
    performance: {now: () => GLib.get_monotonic_time() / 1000},
    btoa: s => GLib.base64_encode(Uint8Array.from(s, c => c.charCodeAt(0))),
    atob: b64ToString,
    addEventListener() {},
    setInterval: () => 0,  // no real-time updates
    fetch: async url => {
        allowed(url, "polytrack_physics.wasm");
        const a = bytes(filepath("polytrack_physics.wasm"));
        return {ok: true, arrayBuffer: async () => a.buffer.slice(a.byteOffset, a.byteOffset + a.length)};
    },
    importScripts: url => {
        allowed(url, "lib/polytrack_physics.js");
        (0, eval)(decoder.decode(bytes(filepath("polytrack_physics.js"))));
    },
    postMessage: message => {
        if (message?.carId === undefined) return;  // worker readiness
        requireValue(outstanding !== null && message.carId === outstanding, "Unmatched car response");
        requireValue(typeof message.result === "boolean", "Missing verifier verdict");
        values.push(message.result);
        outstanding = null;
    },
});
// GJS 1.80 supports Wasm modules, but disables the native asynchronous
// compilation API. Construct a synchronous module from the same cached bytes.
WebAssembly.compile = async source => new WebAssembly.Module(source);
WebAssembly.instantiate = async (source, imported) => {
    if (source instanceof WebAssembly.Module) return new WebAssembly.Instance(source, imported);
    const module = new WebAssembly.Module(source);
    return {module, instance: new WebAssembly.Instance(module, imported)};
};
WebAssembly.instantiateStreaming = async (response, imported) =>
    WebAssembly.instantiate(await (await response).arrayBuffer(), imported);
(0, eval)(decoder.decode(bytes(filepath("simulation_worker.bundle.js"))));
requireValue(typeof globalThis.onmessage === "function", "No message handler");
send(initMessage);
GLib.timeout_add(GLib.PRIORITY_DEFAULT, 5, pollBatch);
GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 60 + requests.length * 5, () => {
    loop.quit();
    return GLib.SOURCE_REMOVE;
});
loop.run();
requireValue(done && values.length === requests.length, "Incomplete verification batch");
print(JSON.stringify({gjs: GJS.version, values}));
