# Dark Reader KDE: colors from the Plasma color scheme

## Intent

A personal fork of Dark Reader in which web pages take their background, text,
selection and scrollbar colors from the active KDE Plasma color scheme, so pages look like
part of the desktop. The owner's Plasma accent comes from the wallpaper
(`accentColorFromWallpaper=true`), so colors change on their own; the fork must follow
those changes live, without any manual export.

Sister project: `~/Projects/vscode-plasma-theme`, which does the same for VS Code and
already reads `kdeglobals` the way KDE does.

## Goals

- A **"Colors from KDE"** toggle in the popup (Colors group). Off by default; off = stock Dark Reader.
- While on, the global theme follows `kdeglobals`:
  - `[Colors:View] BackgroundNormal / ForegroundNormal` → page background / text.
  - `[Colors:Selection] BackgroundNormal` → `selectionColor`.
  - `[Colors:Button] BackgroundNormal` → `scrollbarColor`.
- **Light/dark follows KDE** (decided by the owner): if the View background is dark
  (`getSRGBLightness` from `src/utils/color.ts` < 0.5, the measure Dark Reader's own detector uses), `mode = 1` and the colors go to `darkScheme*`; otherwise
  `mode = 0` and they go to `lightScheme*`.
- Updates arrive within about a second of `kdeglobals` changing (scheme switch, new wallpaper).
- The last received colors are stored in settings, so pages are right immediately after a
  browser restart, before the helper reconnects.
- If the helper is missing or fails, the popup says so in one line with the fix (run
  `install.sh`), and Dark Reader keeps working with the last stored colors.

## Non-goals

- Flatpak Chrome (sandbox blocks native hosts), Firefox, Thunderbird.
- Recoloring Chrome's own UI (tabs, toolbar).
- Overriding per-site custom themes or presets: those stay the user's choice.
- Upstreaming to darkreader/darkreader; publishing to the Chrome Web Store.

## Anti-goals

- Any noticeable slowdown of page rendering. The change only swaps theme colors; the helper
  idles between file changes.
- Exposing the colors to web pages or the network (no localhost server).

## Constraints

- Target browser: Google Chrome Beta (rpm), profile `~/.config/google-chrome-beta`; the
  installer also registers for `google-chrome` and `chromium` if their config dirs exist.
- Build: Chrome MV3 (`npm run debug:watch:mv3` / `build --chrome-mv3`), loaded unpacked.
- The fork has its own extension ID; stock Dark Reader must be disabled while it runs. Site
  lists move over via Dark Reader's own settings export/import.
- No Python dependencies beyond the standard library.

## Approaches

1. **Native messaging helper (chosen).** The extension keeps a `chrome.runtime.connectNative`
   port to a small Python host that reads and watches `kdeglobals` and pushes colors.
   Live updates, nothing listening on the network; costs a one-time `install.sh`. An open
   native port also keeps the MV3 service worker alive, so pushes are not lost.
2. **Export script → Dark Reader settings JSON.** No fork needed, but every wallpaper change
   needs a manual re-import. Rejected: the accent changes with the wallpaper.
3. **Local HTTP service polled by the extension.** Live, but adds a systemd unit and a port
   any web page could probe. Rejected.

## Design

### Native host (`native-host/`)

- `kde_colors_host.py` — Chrome native messaging protocol (4-byte little-endian length +
  UTF-8 JSON) on stdin/stdout.
- Reads KConfig layers and merges them, later wins: `/etc/xdg/kdeglobals`,
  `$XDG_CONFIG_HOME/kdedefaults/kdeglobals`, `$XDG_CONFIG_HOME/kdeglobals` (port of
  `vscode-plasma-theme/src/kdeglobals.ts`).
- Message to the extension:
  `{"type":"colors","colors":{"view":{"bg":"#09191a","fg":"#efffff"},"selection":{"bg":…,"fg":…},"button":{"bg":…,"fg":…},"window":{…}}}`
  or `{"type":"error","message":"…"}`.
- On connect, sends colors once; then polls the mtimes of the three files every second
  (handles KDE's write-by-rename) and sends again only if the resulting colors changed.
- Exits when stdin closes (Chrome disconnects).
- `install.sh` — writes `org.darkreader_kde.host.json` (absolute host path,
  `allowed_origins: ["chrome-extension://<fixed id>/"]`) into each browser's
  `NativeMessagingHosts/`, makes the host executable. `uninstall.sh` removes it.

### Stable extension ID

- Add a `"key"` (public key) to `src/manifest-chrome-mv3.json`, so the unpacked fork's ID is
  the same on every machine/path and `install.sh` can hardcode it. Key pair generated once;
  the private key is not committed.
- Add `"nativeMessaging"` to `permissions` in the MV3 manifest only.

### Extension

- `UserSettings.kdeSync: boolean` (default `false`) in `definitions.d.ts` / `defaults.ts`;
  validated in the settings validator like the other booleans.
- `src/background/kde-sync.ts`:
  - `start()` when `kdeSync` turns on (and at startup if on): `connectNative`.
  - On `colors`: `kdeColorsToTheme(colors)` → `Partial<Theme>`; if it differs from the
    current theme, apply through the same path as `setTheme` (store + `onSettingsChanged`).
  - On disconnect/error: remember the error text for the popup; reconnect with backoff
    (1 s, 5 s, 30 s, then every 5 min via `chrome.alarms`) while `kdeSync` stays on.
  - `stop()` when `kdeSync` turns off: disconnect; colors stay as they are (the user can reset).
- `src/utils/kde-colors.ts`: pure `kdeColorsToTheme()` (luminance, mode, field mapping) —
  unit-tested with jest.
- `ExtensionData` gains `kde: {connected: boolean; error: string | null}` for the popup.
- Popup (`ui/popup/theme/page`, Colors group): "Colors from KDE" checkbox at the top. While on,
  Background, Text, Scrollbar, Selection, Color scheme and the light/dark Scheme switch are
  shown disabled with "from KDE"; a status line shows "Connected" or the error with
  "run native-host/install.sh".

## Testing

- Python `unittest`: INI parsing, layer merging, message framing, change detection.
- Jest unit: `kdeColorsToTheme` for dark and light schemes, missing sections.
- Manual: install host, load unpacked build in Chrome Beta, switch Plasma scheme and
  wallpaper, watch an open page recolor.

## Left to the builder

- Exact backoff numbers and the wording of the popup strings (English only, no i18n).
- Whether the host's poll interval is 1 s or uses inotify via ctypes, as long as updates
  land within about a second and idle CPU stays negligible.
