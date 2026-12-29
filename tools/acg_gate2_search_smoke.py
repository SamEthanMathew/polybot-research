"""Seal and repeat the small, reference-only search engineering smoke."""
import json
from pathlib import Path
import subprocess
import tempfile

from acg_gate2_smoke import NODE, ROOT, capture, digest

DRIVER = ROOT / 'tools/acg_gate2_search_smoke.mjs'


def main():
    private = ROOT / 'runs/research/acg-followup/gate'
    private.mkdir(parents=True, exist_ok=True)
    before = capture(DRIVER, extra=(Path(__file__).resolve(),))
    folder = Path(tempfile.mkdtemp(prefix='gate2-search-smoke-', dir=private))
    seal = folder / 'manifest.json'
    seal.write_text(json.dumps(before, sort_keys=True, indent=2) + '\n')
    runs = [json.loads(subprocess.check_output([str(NODE), str(DRIVER)], cwd=ROOT, text=True)) for _ in range(2)]
    assert capture(DRIVER, extra=(Path(__file__).resolve(),)) == before, 'smoke inputs changed'
    assert runs[0] == runs[1], 'search smoke differs between fresh processes'
    result = {'kind': 'search-engineering-smoke-only', 'fresh_process_matches': 2,
              'module_files': len(before['module_graph']), 'input_files': len(before['inputs']),
              'strict_incumbent_replay_and_verification': True,
              'same_reference_donor_not_acquired': True, 'source_manifest_sha256': digest(seal)}
    (folder / 'result.json').write_text(json.dumps({'summary': result, 'runs': runs}, sort_keys=True, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
