# Lyrics Status

Show the current song, synced lyrics and cover art in Discord Rich Presence while listening on Windows. Lyrics Status reads the Windows media session, so the player must expose track details and playback position.

**Windows x64 · Vietnamese and English interface · [Version 1.2.0](https://github.com/ANGCET/LyricsStatus/releases/tag/v1.2.0)**

## Choose a download

Both downloads include the same standalone app. No installation or Python is required. Quit any earlier version from the system tray first.

| Download | Use it when |
| --- | --- |
| [Portable ZIP](https://github.com/ANGCET/LyricsStatus/releases/download/v1.2.0/LyricsStatus-Portable-1.2.0-win-x64.zip) | You want the app, instructions and license files together. Extract the ZIP and run `LyricsStatus.exe`. |
| [LyricsStatus.exe](https://github.com/ANGCET/LyricsStatus/releases/download/v1.2.0/LyricsStatus.exe) | You just need the executable. Save it in a permanent folder before enabling startup. |

The executable is unsigned. Compare the SHA-256 value with the matching entry in [SHA256SUMS.txt](https://github.com/ANGCET/LyricsStatus/releases/download/v1.2.0/SHA256SUMS.txt). In PowerShell, run the following in the download folder, substituting the ZIP name if needed.

```powershell
Get-FileHash .\LyricsStatus.exe -Algorithm SHA256
```

## Moving between views

Click a tab or press Ctrl+Tab and Ctrl+Shift+Tab to move between views. The album panel picks up colors from the cover. Timed lyrics roll into the center, with the previous and next lines shown in the background. The animated bars indicate playback and are not audio level meters. These effects run locally and do not change the Discord update interval.

## Interface language

Open **Cài đặt** (the second tab) and use **Ngôn ngữ / Language** to choose **English** or **Tiếng Việt**. The interface, system tray menu and new app messages switch immediately. Your choice is saved automatically. Song titles, lyrics, custom button labels and existing log entries stay in their original language.

## Set up Discord

Open Lyrics Status and go to **Cài đặt / Settings** and enter your own numeric **Discord Application ID** from the [Discord Developer Portal](https://discord.com/developers/applications). Select or create an application and copy its Application ID. This field starts empty. Syncing requires an ID.

Upgrading from an earlier build? Saved settings take precedence. Replace any old ID with your own and review your buttons before starting. If the previous installation starts with Windows, quit it from the tray before updating.

1. Open Discord desktop and play a song in Mochy, the default player. Enable Discord activity sharing if you want others to see your status.
2. For another player, open **Cài đặt** (Settings) and enter its Windows media app identifier. Separate multiple filters with commas, for example `mochy, msedge, chrome`. A blank filter accepts all media sessions.
3. Click **Bắt đầu** (Start). Open **Đang phát** (Now playing) to see the cover, three lyric lines and a read-only progress bar.
4. To change settings while running, click **Dừng** (Stop), edit the settings and click **Bắt đầu** again.

| Control | What it does |
| --- | --- |
| **Tên bài hát** / **Lyrics** | Choose the track title or lyric as the Discord status when supported. |
| **Bù trễ lyrics** | Adjust timing by up to 10 seconds in either direction. Positive values show lyrics earlier. |
| **Nút Discord** | Button 1 links to [GitHub](https://github.com/ANGCET/LyricsStatus) by default. Button 2 is blank. Clear both fields to remove a button. Each needs a label and an HTTP or HTTPS URL. |
| **Nhật ký** | Check detected media identifiers, lookup results and connection errors. |
| **Thoát hẳn** | Quit completely. Closing the window hides it in the system tray. Launching again restores the window in the same Windows session. |

## Privacy and limitations

- The app uses the configured Discord Application ID. No default ID is bundled. Use only an Application ID in this field. Never enter an account token, bot token, password or client secret.
- Track title, artist and sometimes duration are sent to LRCLIB, NetEase, iTunes or Deezer for lyrics and artwork. The app downloads artwork from returned image URLs. No lyrics catalog is bundled.
- Browser titles may be queried **before** the music filter decides whether to display them. Exclude browsers from the player filter if you want to avoid these lookups. Detection is approximate.
- When active, the app sends song details, lyrics, timing, artwork links and any configured buttons to Discord. Use links you are comfortable sharing. Avoid private URLs and signed links.
- Settings are stored in `%APPDATA%\LyricsStatus\config.json`. Both download options share this file. Startup is optional and uses the current user's Windows Run key.
- Discord updates are spaced at least four seconds apart. Short lines may be skipped. Lyrics and cover matches depend on external services and the recording version.

## Troubleshooting

**No song detected?** Check the player identifier in **Nhật ký**. Verify the player appears in Windows media controls and is actively playing. Try one player at a time.

**No Discord activity?** Open the desktop client in the same Windows session. Check the Application ID and activity sharing. The app retries the connection automatically.

**Missing lyrics or wrong version?** Failed lookups are cached for 60 seconds. Leave the song playing to retry. Successful results may be reused for an hour. For live versions or remixes, a matching timed recording may be unavailable.

**Reporting a bug?** Include your Windows version, player, app version and reproduction steps. Remove usernames, private media titles and links from screenshots and logs. Do not attach your configuration file.

## Update or remove

Quit via **Thoát hẳn** before replacing the portable EXE. If you previously used the installer, disable startup in the old version before switching to the portable app. You can remove the installed copy in Windows Settings → Apps → Installed apps → Lyrics Status. Settings are retained. Enable startup again from the new location if needed. To remove a portable copy, disable startup and quit before deleting its folder.

## Build and test

Use Windows x64 with Python 3.13, Tk and a desktop session. The installer build also needs Inno Setup 7 with `ISCC.exe` on PATH or the `ISCC` environment variable set to its full path. Run these commands in Command Prompt from the source folder.

```bat
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -X utf8 test_phase1.py
python -X utf8 test_phase2_ui.py
python -X utf8 test_language.py
python -X utf8 test_motion.py
python lyrics_app.py
```

Quit the app before building. Run `build.bat` for both binaries, or `python -m PyInstaller --noconfirm --clean LyricsStatus.spec` for the standalone EXE. Outputs go to `dist`. Update `VERSION` in `release.py` and the documentation together for future releases.

## Credits

This independent project uses Discord Rich Presence, Windows media controls, LRCLIB, NetEase, iTunes and Deezer. It is not affiliated with these services. See `THIRD_PARTY_NOTICES.txt` for dependency notices.

## Author

Created by `multiverse_labyrinth` on Discord.

## License

Lyrics Status is released under the [MIT License](LICENSE). Third-party components retain their respective licenses.
