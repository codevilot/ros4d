"""Pack pure Python Launch dependencies into a ZIP. Keep native modules on disk."""
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(sys.argv[1])
src = root / 'python'
dest = root / 'launch.zip'
if dest.exists():
    sys.exit(f'Already packed: {dest}')
packed = []
with ZipFile(dest,'x', ZIP_DEFLATED, compresslevel=9) as z:
    for pkg in sorted(src.iterdir()):
        # Lark reads its grammar resources from disk.
        if not pkg.is_dir() or pkg.name == 'lark' or pkg.name.endswith('.egg-info'):
            continue
        for f in sorted(pkg.rglob('*')):
            if f.is_file() and f.suffix != '.so':
                z.write(f, f.relative_to(src))
                packed.append(f)
with ZipFile(dest) as z:
    if z.testzip() is not None:
        sys.exit('Launch archive failed validation')
for path in packed:
    path.unlink()
for path in sorted(src.rglob('*'), reverse=True):
    if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
        path.rmdir()
