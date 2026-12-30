<img width="460" height="215" alt="header" src="https://github.com/user-attachments/assets/017e1017-b870-41b6-b8c8-b7101eb4508c" />


# 5omeday for PS Vita and Nintendo 3DS (unofficial fan port)

This is not made or endorsed by the creators of 5omeday. No game files are included.
You need your own Steam copy of the game.

**Do not share the files you build** (`.vpk`, `.3dsx`, `.cia`): they contain the game's art, audio and text.

## PS Vita

### Requirements
- A Windows PC with 5omeday installed from Steam
- Python 3.13
- A PS Vita or PS TV with HENkaku and VitaShell

### Install
1. Download and extract `5omeday_PSVita.zip`.
2. Run `build_exe.bat`, then run `dist\5omedayVitaInstaller.exe`.
3. Copy `5omeday.vpk` (created next to the installer) to your Vita and install it with VitaShell.

### Achievement icons (optional)
Sign in to Steam in your browser, open
`https://steamcommunity.com/my/stats/3030980/?tab=achievements&l=english`,
zoom out to 25%, scroll to the bottom and save the page (Ctrl+S, "Webpage, Complete")
next to the installer before running it. Never upload that page: it has your account data.

### Controls
| Action | Touch | Buttons |
|---|---|---|
| Advance text | Tap | X |
| Choose | Tap an answer | Up/Down + X |
| Red button | Tap it | Triangle |
| Pause menu | MENU (top left) | START |
| Back | BACK (top left) | Circle |

## Nintendo 3DS

### Requirements
- A Windows PC with 5omeday installed from Steam
- Python 3.13 and devkitPro (3DS development)
- A 3DS with custom firmware

### Build
1. Download and extract `5omeday_3DS.zip`.
2. Open PowerShell in that folder and run `py -3.13 -m pip install UnityPy TypeTreeGeneratorAPI`
3. Optional, for a CIA: put `makerom.exe` and `bannertool.exe` in the same folder.
4. Run `py -3.13 build_3ds.py`. The files are created in `5omeday_3ds`.

### Install the CIA with FBI
1. Copy `5omeday.cia` to your SD card.
2. Open **FBI**/**3dsDL** and select **SD**.
3. Find `5omeday.cia`, press A and choose **Install CIA**.
4. Go back to the HOME Menu and open 5omeday.

### Or use the Homebrew Launcher
Copy `5omeday.3dsx` to the `/3ds/` folder on the SD card and open it from the Homebrew Launcher.

### No sound?
Open the Rosalina menu (L + Down + SELECT), choose **Miscellaneous options**, then **Dump DSP firmware**.

### Controls
| Action | Touch | Buttons |
|---|---|---|
| Advance text | Tap the bottom screen | A |
| Choose | Tap an answer | Up/Down + A |
| Red button | Tap it | X |
| Pause menu | MENU (top left; bottom left on choices) | START |
| Gallery | Tap a picture | Left/Right, A (next image) |
| Leave gallery | BACK (bottom left) | B |

## Credits
- 5omeday: planning, scenario and programming by Indigo Ingots; art by polaritia;
  music and sound by Kazura's MUSIC; voice of Mari by Nako Natsuki; published by Waku Waku Games.
  Please buy the game on Steam.
- Lua Player Plus Vita by Rinnegatamante
- devkitPro (3DS)
- Port by TheDarknessZs
