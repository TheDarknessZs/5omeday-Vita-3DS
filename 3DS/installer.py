"""5omeday PS Vita installer: builds 5omeday.vpk from the user's own Steam copy."""
import json
import re
import shutil
import sys
import tempfile
import traceback
import urllib.request
from pathlib import Path

import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

import crear_vita

APP_ID = "3030980"
EBOOT_URL = "https://github.com/Rinnegatamante/lpp-vita/releases/download/Nightly/eboot_safe.bin"
HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def steam_folders():
    found = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            found.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
    except (ImportError, OSError):
        pass
    found.append(Path(r"C:\Program Files (x86)\Steam"))
    for steam in list(found):
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            text = vdf.read_text(encoding="utf-8", errors="replace")
            found += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    return found


def data_folder(folder):
    data = Path(folder) / "5omeday_Data"
    return data if data.is_dir() else None


def find_game():
    for library in steam_folders():
        manifest = library / "steamapps" / f"appmanifest_{APP_ID}.acf"
        if manifest.is_file():
            match = re.search(r'"installdir"\s+"([^"]+)"', manifest.read_text(encoding="utf-8", errors="replace"))
            if match:
                data = data_folder(library / "steamapps" / "common" / match.group(1))
                if data:
                    return data
    typed = input("Game not found. Paste the folder that contains 5omeday.exe: ").strip().strip('"')
    data = data_folder(typed)
    if not data:
        raise SystemExit("5omeday_Data was not found in that folder.")
    return data


def get_eboot():
    eboot = HERE / "eboot_safe.bin"
    if not eboot.is_file():
        print("Downloading Lua Player Plus Vita...")
        try:
            with urllib.request.urlopen(EBOOT_URL, timeout=60) as response:
                eboot.write_bytes(response.read())
        except OSError as error:
            raise SystemExit(f"Download failed ({error}). Put eboot_safe.bin next to this program.")
    return eboot


def clean(text):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", text)[:80] or "noname"


def extract(game_data, out):
    env = UnityPy.load(str(game_data))
    generator = TypeTreeGenerator(env.objects[0].assets_file.unity_version)
    generator.load_local_game(str(game_data.parent))
    env.typetree_generator = generator
    for folder in ("Sprite", "Audio", "Datos"):
        (out / folder).mkdir(parents=True, exist_ok=True)

    def target(folder, obj, name, ext):
        origin = clean(obj.assets_file.name)[:40]
        return out / folder / f"{clean(name)}__{origin}_{obj.path_id}{ext}"

    failed = 0
    for obj in env.objects:
        kind = obj.type.name
        try:
            if kind == "Sprite":
                data = obj.read()
                data.image.save(target("Sprite", obj, data.m_Name, ".png"))
            elif kind == "AudioClip":
                data = obj.read()
                for name, content in data.samples.items():
                    target("Audio", obj, Path(name).stem, Path(name).suffix or ".wav").write_bytes(content)
            elif kind == "MonoBehaviour" and obj.assets_file.name in ("level2", "sharedassets2.assets"):
                tree = obj.read_typetree()
                target("Datos", obj, str(tree.get("m_Name", "")), ".json").write_text(
                    json.dumps(tree, ensure_ascii=False, default=str), encoding="utf-8")
        except Exception:
            failed += 1  # a few objects cannot be read and are not needed
    if failed:
        print(f"Skipped {failed} unreadable objects.")


def main():
    print("5omeday for PS Vita - unofficial fan port\n")
    game = find_game()
    print("Game found:", game.parent)
    eboot = get_eboot()
    work = Path(tempfile.mkdtemp(prefix="5omeday_"))
    try:
        print("Reading your game files. This takes a few minutes...")
        extract(game, work)
        shutil.copy(eboot, work / "eboot_safe.bin")
        crear_vita.DESCARGAS = work
        crear_vita.EXTRAIDO = work
        crear_vita.SALIDA = HERE / "5omeday.vpk"
        crear_vita.ARTE = HERE
        print("Building the VPK...")
        crear_vita.main()
        print("\nDone! Copy 5omeday.vpk to your Vita and install it with VitaShell.")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as stop:
        print(stop)
    except Exception:
        traceback.print_exc()
    input("\nPress Enter to close.")
