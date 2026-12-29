"""Seal inputs, then run the reference-only engine smoke in two fresh processes.

This is engineering validation, not a study or a scientific acquisition run.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NODE = Path.home() / '.local/node/bin/node'
SEALER = ROOT / 'tools/acg_gate2_seal.mjs'
DRIVER = ROOT / 'tools/acg_gate2_smoke.mjs'
META = ROOT / 'results/research/acg-audit/replay.json'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def capture(entry=DRIVER, extra=()):
    parsed = subprocess.check_output([str(NODE), '--no-warnings', '--experimental-vm-modules', str(SEALER), str(entry)],
                                     cwd=ROOT, text=True)
    module_graph = json.loads(parsed)
    meta = json.loads(META.read_text())
    cache = ROOT / '.cache/polytrack' / meta['game']
    assets = [p for p in cache.iterdir() if p.is_file()]
    assets += [cache / 'tracks/desert-1.json', ROOT / 'runs/tas/desert-1.json', META,
               SEALER, Path(__file__).resolve(), NODE, Path(sys.executable).resolve(), *extra]
    return {'module_graph': module_graph, 'inputs': {str(p.resolve()): digest(p) for p in sorted(assets)},
            'node': subprocess.check_output([str(NODE), '--version'], text=True).strip(),
            'python': sys.version, 'kind': 'engineering-smoke-only'}


def main():
    private = ROOT / 'runs/research/acg-followup/gate'
    private.mkdir(parents=True, exist_ok=True)
    before = capture()
    folder = Path(tempfile.mkdtemp(prefix='gate2-smoke-', dir=private))
    seal = folder / 'manifest.json'
    seal.write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
    runs = []
    for _ in range(2):
        result = subprocess.check_output([str(NODE), str(DRIVER)], cwd=ROOT, text=True)
        runs.append(json.loads(result))
    assert capture() == before, 'inputs changed during smoke'
    stable = lambda row: {k: v for k, v in row.items() if k != 'verifier_timing'}
    assert stable(runs[0]) == stable(runs[1]), 'fresh-process replay mismatch'
    assert all(row['opaque_game_verify'] and row['failed_candidate_preserved_incumbent'] for row in runs)
    result = {'kind': 'engineering-smoke-only', 'fresh_process_matches': len(runs),
              'module_files': len(before['module_graph']), 'input_files': len(before['inputs']),
              'non_timing_matches': True, 'strict_crossings_match': True,
              'separate_opaque_verifier_calls': [r['verifier_calls'] for r in runs],
              'source_manifest_sha256': digest(seal)}
    (folder / 'result.json').write_text(json.dumps({'summary': result, 'runs': runs}, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
