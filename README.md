# 5omeday for PS Vita (unofficial fan port)

This is not made or endorsed by the creators of 5omeday. No game files are included.
You need your own copy of the game.

## Requirements
- A Windows PC with 5omeday installed from Steam
- A PS Vita or PS TV with HENkaku and VitaShell
- An internet connection the first time

## Install
1. Put `5omedayVitaInstaller.exe` in an empty folder and run it.
2. Wait until it says "Done". It creates `5omeday.vpk` in the same folder.
3. Copy the VPK to your Vita and install it with VitaShell.

Do not share the VPK you create: it contains the game's art, audio and text.

## Controls
| Action | Touch | Buttons |
|---|---|---|
| Advance text | tap | X |
| Choose | tap an answer | Up/Down + X |
| Red button | tap it | Triangle |
| Pause menu | MENU (top left) | START |

## Credits
- 5omeday: planning, scenario and programming by Indigo Ingots; art by polaritia;
  music and sound by Kazura's MUSIC; voice of Mari by Nako Natsuki; published by Waku Waku Games.
  Please buy the game on Steam.
- Lua Player Plus Vita by Rinnegatamante (downloaded by the installer).
- Port by: TheDarknessZs

## Nintendo 3DS
Needs Python 3.13, devkitPro (3DS development), and `pip install UnityPy TypeTreeGeneratorAPI`.
Run `py -3.13 build_3ds.py`. The result is in `5omeday_3ds`. For a CIA, first put `makerom.exe`
and `bannertool.exe` next to the scripts. Do not share the files you build.
