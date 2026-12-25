"""Create a verified Nova backup after project updates."""
from contextlib import closing
from pathlib import Path
import argparse
import os
import sqlite3
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path.home() / 'Downloads' / 'ProjectNova_Backup_Latest.zip')
    output = parser.parse_args().output.resolve()
    if output.is_relative_to(root):
        raise SystemExit('Place the backup outside the Nova project folder.')
    output.parent.mkdir(parents=True, exist_ok=True)
    excluded = {'.venv', '__pycache__', '.git', 'node_modules'}
    with tempfile.TemporaryDirectory() as scratch:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
        try:
            with ZipFile(temporary, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
                for base, dirs, files in os.walk(root):
                    dirs[:] = sorted(d for d in dirs if d not in excluded)
                    for name in sorted(files):
                        path = Path(base) / name
                        if path.is_symlink() or path.suffix in {'.pyc', '.tmp', '.stop'} or name.endswith(('-wal', '-shm', '-journal')):
                            continue
                        source = path
                        if path.suffix in {'.sqlite3', '.db'}:
                            source = Path(scratch) / 'snapshot.sqlite3'
                            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as original, closing(sqlite3.connect(source)) as snapshot:
                                original.backup(snapshot)
                        archive.write(source, 'ProjectNova/' + path.relative_to(root).as_posix())
                archive.writestr('RESTORE.txt', 'Extract ProjectNova, run setup.cmd, then open NovaLauncher.exe. GPU dependencies and external model caches may need reinstalling.\n')
            with ZipFile(temporary) as archive:
                if archive.testzip() or 'ProjectNova/server.py' not in archive.namelist():
                    raise RuntimeError('Backup verification failed.')
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)
    print('Verified backup:', output)

if __name__ == '__main__':
    main()
