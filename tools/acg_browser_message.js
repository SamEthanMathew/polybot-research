// Executed only in an isolated local page. Communication with the private worker uses postMessage.
async ({init, track, requests}) => {
  function revive(_key, obj) {
    if (obj && typeof obj === "object" && Object.hasOwn(obj, "__f32")) {
      const bytes = Uint8Array.from(atob(obj.__f32), ch => ch.charCodeAt(0));
      return new Float32Array(bytes.buffer);
    }
    return obj;
  }
  const configuration = JSON.parse(init, revive);
  const data = JSON.parse(track, revive);
  if (configuration.messageType !== 0 || configuration.isRealtime) throw Error("Invalid worker configuration");
  return new Promise((resolve,reject) => {
    const worker = new Worker("simulation_worker.bundle.js");
    const answers = [];
    let ready = false;
    let outstanding = null;
    let timer;
    const expire = () => {
      clearTimeout(timer);
      timer = setTimeout(() => fail("Timed out waiting for worker"), 60000);
    };
    const fail = reason => {
      clearTimeout(timer);
      worker.terminate();
      reject(Error(reason));
    };
    const next = () => {
      if (answers.length === requests.length) {
        clearTimeout(timer);
        worker.terminate();
        resolve({ready,answers});
        return;
      }
      const {recording, target} = requests[answers.length];
      outstanding = 1000 + answers.length;
      expire();
      worker.postMessage({
        messageType: 1, carId: outstanding, trackData: data.trackData,
        carRecording: recording, mountainVertices: data.mountainVertices,
        mountainOffset: data.mountainOffset, targetFrames: target
      });
    };
    worker.onerror = () => fail("Worker error");
    worker.onmessageerror = () => fail("Message error");
    worker.onmessage = ({data:msg}) => {
      if (!ready) {
        // Spelling and code used in this build's response to the determinism check.
        if (msg?.carId !== undefined || msg?.messageType !== 9 || msg?.isDeterminstic !== true)
          return fail("Unexpected determinism response");
        ready = true;
      } else {
        if (outstanding === null || msg?.carId !== outstanding || typeof msg.result !== "boolean")
          return fail("Unmatched worker verdict");
        answers.push(msg.result);
        outstanding = null;
      }
      next();
    };
    expire();
    worker.postMessage(configuration);
    worker.postMessage({messageType: 2});
  });
}
