"""Build the playground from the pinned editor, without altering the native checkout."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
public = here.parent / 'public'
# Pin the native editor, game and render.blood workflow graph together.
source = 'c7d2919fa9b2760eb502b80ac0a0d8c2fc82b3e2'


def build(work):
    def run(*args, **kwargs):
        subprocess.run(args, cwd=work, check=True, **kwargs)

    archive = subprocess.check_output(['git', 'archive', source, 'src', 'package.blood',
                                       'package.lock'], cwd=root)
    run('tar', '-xf', '-', input=archive)
    # Patch only the staged tree. A changed host interface must fail the build.
    run('patch', '-p1', '--batch', '--fuzz=0', '-i', here / 'host.patch')
    # Native Blood scans the whole repository. Only materialize these modules here.
    for file in here.glob('*.blood.in'):
        shutil.copy(file, work / 'src' / file.stem)
    # The archived browser host has its own package pin.
    compiler = subprocess.check_output(
        ['bash', 'tools/toolchain.sh', '0.0.22'], cwd=root, text=True).strip()
    env = os.environ.copy()
    env.pop('BLOOD_TOOLCHAIN', None)
    run(compiler, '--frozen', 'pkg', 'fetch', env=env)
    run(compiler, 'build', 'neoblood', '--target', 'wasm32-unknown-unknown',
        '--emit', 'cdylib', '-o', 'neoblood.wasm', env=env)
    run('node', here / 'test.mjs', work / 'neoblood.wasm')
    shutil.copyfile(work / 'neoblood.wasm', public / 'neoblood.wasm')
    notices = [root / 'LICENSE', *sorted((root / 'third_party' / 'blood').iterdir())]
    (public / 'notices.txt').write_text(
        'Neoblood browser edition · Blood · render.blood\n\n' +
        '\n\n'.join(file.name + '\n' + file.read_text() for file in notices))


if __name__ == '__main__':
    (root / '.blood').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / '.blood') as name:
        build(Path(name))
