"""Package the editable report and hash-checked pinned inputs; never bundle fonts."""
import argparse
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

from figures import META, SNAPSHOT

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='workdir/final-report/FROG_Report_Editable_Master.zip')
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    inputs = {p for row in META for p in row[3].split(';') if not p.startswith('https://')}
    for chapter in (HERE / 'chapters').glob('*.md'):
        inputs.update(re.findall(r'^:::code ([^|]+)\|', chapter.read_text(encoding='utf-8'), re.M))
    inputs.add('wiki/presentations/assets/frog-overview-provenance.json')
    manifest = {'revision': SNAPSHOT, 'files': {}}
    prefix = 'wiki/project/final-report/'
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(HERE.rglob('*')):
            relative = path.relative_to(HERE)
            if path.is_file() and '__pycache__' not in relative.parts and 'pinned-inputs' not in relative.parts:
                archive.write(path, prefix + relative.as_posix())
        for path in sorted(inputs):
            raw = subprocess.check_output(['git', 'show', f'{SNAPSHOT}:{path}'], cwd=ROOT)
            manifest['files'][path] = hashlib.sha256(raw).hexdigest()
            archive.writestr(prefix + 'pinned-inputs/' + path, raw)
        archive.writestr(prefix + 'pinned-inputs/manifest.json', json.dumps(manifest, indent=2))
        archive.writestr('START_HERE.txt',
            'FROG editable report master\n\n'
            'Extract this entire ZIP. From the extracted root on Windows, run:\n'
            'python wiki/project/final-report/build_report.py --output workdir/final-report --require-pages 50\n\n'
            'Install requirements.txt first if needed. Times New Roman, Arial and Consolas must be installed locally.\n'
            'No font files are included. Pinned inputs are SHA-256 checked before use; no Git checkout is required.\n'
            'Read wiki/project/final-report/README.md and submission.json for prerequisites and unresolved submission details.\n'
            'This archive contains project source and evidence: share only with authorized recipients.\n')
    print(json.dumps({'archive': str(output), 'pinned_inputs': len(inputs),
                      'bytes': output.stat().st_size,
                      'sha256': hashlib.sha256(output.read_bytes()).hexdigest()}, indent=2))


if __name__ == '__main__':
    main()
