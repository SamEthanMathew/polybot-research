"""Run the frozen part inspection under a bounded, process-local socket deny filter."""
from __future__ import annotations

import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
NODE = Path('/usr1/home/semathew/.local/node/bin/node')
FILES = [Path(__file__).resolve(), NODE, ROOT / 'tools/acg_newsource_parts.mjs',
         ROOT / 'tools/polysim/polysim.mjs', ROOT / 'docs/research/acg-followup/new-sources/part-inspection-plan.md',
         *(ROOT / '.cache/polytrack/0.6.3' / name for name in
           ('init.json', 'tracks/summer-1.json', 'simulation_worker.bundle.js', 'polytrack_physics.js', 'polytrack_physics.wasm'))]
OUT = ROOT / 'runs/research/acg-followup/new-sources/part-inspection.json'

class Filter(ctypes.Structure):
    _fields_ = [('code', ctypes.c_ushort), ('jt', ctypes.c_ubyte), ('jf', ctypes.c_ubyte), ('k', ctypes.c_uint)]

class Program(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ushort), ('filter', ctypes.POINTER(Filter))]

def deny_network() -> None:
    # Linux x86-64 syscalls: socket, connect, sendto, sendmsg, socketpair, sendmmsg.
    denied = (41, 42, 44, 46, 53, 307)
    instructions = [Filter(0x20, 0, 0, 0)]  # load syscall number
    for number in denied:
        instructions.extend((Filter(0x15, 0, 1, number), Filter(0x06, 0, 0, 0x00050000 | errno.EPERM)))
    instructions.append(Filter(0x06, 0, 0, 0x7fff0000))  # allow
    array = (Filter * len(instructions))(*instructions)
    prog = Program(len(instructions), array)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) != 0 or libc.prctl(22, 2, ctypes.byref(prog), 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'could not install seccomp filter')

def child(args: list[str]) -> dict:
    try:
        p = subprocess.run(args, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           close_fds=True, timeout=20, preexec_fn=deny_network, check=False)
        return {'returncode': p.returncode, 'stdout': p.stdout[:12000], 'stderr': p.stderr[:2000]}
    except subprocess.TimeoutExpired:
        return {'timeout_seconds': 20}
    except Exception as exc:
        return {'launch_error': f'{type(exc).__name__}: {exc}'}

def main() -> int:
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise SystemExit('unsupported platform for fixed seccomp syscall numbers')
    if OUT.exists():
        raise SystemExit('result already exists; preserve it and choose a separately planned output')
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in FILES}
    check = child([sys.executable, '-c', 'import socket,errno\ntry: socket.socket()\nexcept OSError as e: print(e.errno)'])
    result = {'schema': 'acg.newsource.part-inspection.v1', 'hashes': hashes,
              'isolation_test': check, 'unix_time': time.time()}
    if check.get('returncode') != 0 or check.get('stdout', '').strip() != str(errno.EPERM):
        result['error'] = 'socket deny verification failed; no track probe dispatched'
    else:
        result['probe'] = child([str(NODE), str(ROOT / 'tools/acg_newsource_parts.mjs')])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result[key] for key in ('isolation_test', 'probe', 'error') if key in result}, indent=2))
    return int('error' in result or result['probe'].get('returncode') != 0)

if __name__ == '__main__':
    raise SystemExit(main())
