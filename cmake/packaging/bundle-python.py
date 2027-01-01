"""Small CPython 3.12 runtime for launch, built from Ubuntu 24.04."""
from pathlib import Path
import shutil
import sys
import zipfile

dest = Path(sys.argv[1])
lib = dest / "lib"
dyn = lib / "python3.12/lib-dynload"
dyn.mkdir(exist_ok=True, parents=True)
(dest / "bin").mkdir(exist_ok=True)
shutil.copy2("/usr/bin/python3.12", dest / "bin")
stdlib = Path("/usr/lib/python3.12")
shutil.copy2(stdlib / "LICENSE.txt", dest)
# zipimport handles Python sources. Shared objects must remain real files.
with zipfile.ZipFile(lib / "python312.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(stdlib.rglob("*.py")):
        rel = path.relative_to(stdlib)
        if rel.parts[0] not in {"test", "idlelib", "tkinter", "ensurepip", "venv", "turtledemo"}:
            archive.write(path, str(rel))
modules = """
_asyncio _bz2 _contextvars _ctypes _decimal _hashlib _json _lzma
_multiprocessing _posixshmem _queue _ssl _zoneinfo mmap resource termios
"""
for module in modules.split():
    (so,) = (stdlib / "lib-dynload").glob(module + ".*.so")
    shutil.copy2(so, dyn)
