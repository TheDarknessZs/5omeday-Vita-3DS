"""Builds the 3DS port from your own Steam copy. Needs devkitPro (3DS)."""
import runpy
import tempfile
from pathlib import Path

import installer
import crear_3ds as d

work = Path(tempfile.mkdtemp(prefix="5omeday_"))
print("Reading your game files...")
installer.extract(installer.find_game(), work)
d.EXTRAIDO = work
d.PROYECTO = installer.HERE / "5omeday_3ds"
runpy.run_path(str(installer.HERE / "crear_3ds_completo.py"), run_name="__main__")
