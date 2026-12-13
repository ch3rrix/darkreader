# Dark Reader KDE: colors from Plasma

This fork of Dark Reader can take page background, text, selection, scrollbar and
light/dark mode from the active KDE Plasma color scheme, and follows it live (new
wallpaper accent, switching between light and dark global themes).

A browser extension cannot read `~/.config/kdeglobals` itself, so a small Python helper
(`kde_colors_host.py`, standard library only) does it. Chrome starts the helper when the
"Colors from KDE" toggle is on and stops it when the toggle is off or Chrome quits. The
helper checks the file once a second and sends colors only when they change.

Works with Google Chrome Beta, Chrome and Chromium installed from packages. Flatpak
browsers are not supported: their sandbox does not run native helpers.

## Install

```sh
npm ci
node tasks/cli.js build --release --chrome-mv3
./native-host/install.sh
```

`install.sh` registers the helper in `~/.config/google-chrome-beta/NativeMessagingHosts/`,
and also for `google-chrome` and `chromium` if their profiles exist. It prints the
extension ID it allowed; `python3 native-host/extension_id.py` prints it too.

Then in Chrome:

1. If you use Dark Reader from the Chrome Web Store, export its settings
   (Dark Reader → Settings → Advanced → Export settings) and disable it.
2. Open `chrome://extensions`, turn on Developer mode, click **Load unpacked** and pick
   `build/release/chrome-mv3`. The ID shown must match the one `install.sh` printed.
3. Import the settings you exported, if any.
4. Turn on KDE colors:
   - default popup: **More** tab → **KDE colors**;
   - new popup design: **See all options** → **Colors** → **Colors from KDE**.

The status line under the toggle says "Following your Plasma color scheme" when it works.
While it is on, the light/dark switch and the color pickers are locked for the global
theme. Per-site themes and presets are left alone.

## Mapping

| KDE (`kdeglobals`) | Dark Reader |
| --- | --- |
| `[Colors:View] BackgroundNormal` | page background |
| `[Colors:View] ForegroundNormal` | page text |
| `[Colors:Selection] BackgroundNormal` (else `[General] AccentColor`) | selection |
| `[Colors:Button] BackgroundNormal` | scrollbar |
| View background lightness < 0.5 | dark mode, else light mode |

Layers are merged like KDE does: `/etc/xdg/kdeglobals`, then
`~/.config/kdedefaults/kdeglobals`, then `~/.config/kdeglobals`.

## Troubleshooting

- **"Specified native messaging host not found"**: run `./native-host/install.sh` again,
  then reopen the popup. If you moved the repository, re-run it so the path is updated.
- **"Access to the specified native messaging host is forbidden"**: the loaded extension
  has a different ID; load the build from this repository, not a copy with another
  `manifest.json`.
- **"KDE helper: kdeglobals not found"**: not a Plasma session, or `XDG_CONFIG_HOME`
  points elsewhere.
- **"KDE helper: cannot read kdeglobals: …"**: none of the kdeglobals files could be read
  (permissions). Fix the permissions; the helper picks the file up again within a second.

## Uninstall

```sh
./native-host/uninstall.sh
```

Then remove the unpacked extension in `chrome://extensions`.

## Development

```sh
python3 -I -B -m unittest discover -s native-host/tests   # helper
npx jest --config=tests/unit/jest.config.mjs tests/unit/utils/kde-colors.tests.ts \
  tests/unit/background/kde-sync.tests.ts tests/unit/ui/kde-status.tests.ts
npm run debug:watch:mv3                                     # rebuilds build/debug/chrome-mv3
```
