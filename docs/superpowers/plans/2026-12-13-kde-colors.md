# Dark Reader KDE Colors Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A "Colors from KDE" toggle that makes Dark Reader's global theme follow the active Plasma color scheme live.

**Architecture:** A stdlib-only Python native messaging host reads and watches `kdeglobals` and pushes color sets over a `chrome.runtime.connectNative` port. A background `KdeSync` class maps them to a `Partial<Theme>` with a pure function and applies it through the existing settings path; the popup shows the toggle and status.

**Tech Stack:** Python 3 stdlib + `unittest`; TypeScript, malevic (popup), jest + ts-jest (`tests/unit/**/*.tests.ts`); Chrome MV3 build (`node tasks/cli.js build --debug --chrome-mv3`).

**Spec:** `docs/superpowers/specs/2026-12-13-kde-colors-design.md`

## Global Constraints

- Native host name: `org.darkreader_kde.host`. Host file: `native-host/kde_colors_host.py`.
- Python: standard library only.
- KConfig layers, later wins: `/etc/xdg/kdeglobals`, `$XDG_CONFIG_HOME/kdedefaults/kdeglobals`, `$XDG_CONFIG_HOME/kdeglobals` (`XDG_CONFIG_HOME` defaults to `~/.config`).
- Mapping: View bg/fg → page background/text; Selection bg → `selectionColor`; Button bg → `scrollbarColor`.
- Dark if `getSRGBLightness(view.bg) < 0.5` → `mode: 1`, `darkScheme*`, `darkColorScheme: 'Default'`; else `mode: 0`, `lightScheme*`, `lightColorScheme: 'Default'`.
- Colors travel as lowercase `#rrggbb`.
- Host polls file mtimes every 1 s and sends only when colors changed.
- `nativeMessaging` permission and the `key` are added to the Chrome MV3 manifest only.
- Setting `kdeSync: boolean`, default `false`. Off = stock Dark Reader behavior.
- Per-site custom themes and presets are never modified.
- Installer registers for `google-chrome-beta`, plus `google-chrome` and `chromium` if their config dirs exist. Flatpak is out of scope.
- UI strings in English only, no i18n.

## Review Focus

- `kdeglobals` absent everywhere (non-KDE session): host sends `{type:'error'}` once and keeps polling; popup shows the error; theme untouched. → Task 1 `test_no_files_is_error`, Task 2 `test_error_then_recovery`.
- File caught mid-write/rename (read raises or is empty): host must not crash and must not send a half-parsed scheme; next tick recovers. → Task 2 `test_read_error_is_skipped`.
- Color values in other KConfig forms (`r,g,b,a`, `#rrggbb`, spaces): parsed the same; alpha dropped. → Task 1 `test_parse_color_forms`.
- Host missing or crashing in a loop: retries back off (1 s, 5 s, 30 s, then alarm every 5 min), never a busy loop; turning the toggle off cancels pending retries. → Task 6 `backs off and stops retrying when disabled`.
- Identical colors re-sent (reconnect, touch of file without change): no theme write, no re-render of tabs. → Task 6 `does not apply unchanged colors`.

---

### Task 1: Host — read and merge kdeglobals

**Files:**
- Create: `native-host/kde_colors_host.py`
- Test: `native-host/tests/test_kdeglobals.py`

**Interfaces:**
- Produces (Python, module `kde_colors_host`):
  - `parse_ini(text: str) -> dict[str, dict[str, str]]` — section name as written inside the outer brackets, nested groups joined as `Colors:Header][Inactive`.
  - `kdeglobals_layers(env: Mapping[str, str]) -> list[str]` — the three paths in layer order.
  - `load_kdeglobals(paths: list[str]) -> dict[str, dict[str, str]] | None` — merged; `None` if no file exists.
  - `parse_color(value: str) -> str | None` — `"9,25,26"`, `"9,25,26,255"`, `" 9, 25, 26 "`, `"#09191A"` → `"#09191a"`; garbage → `None`.
  - `read_scheme(ini) -> dict | {"error": str}` — returns `{"view":{"bg","fg"},"window":{...},"selection":{...},"button":{...}}`. `window` and `button` fall back to `view` when missing; `selection.bg` falls back to `[General] AccentColor`, `selection.fg` to `view.fg`; no usable `[Colors:View]` → `{"error": "kdeglobals has no [Colors:View] colors"}`.

- [ ] **Step 1: Write failing tests** in `native-host/tests/test_kdeglobals.py` (`unittest`, fixture = trimmed copy of a real Plasma 6 dark `kdeglobals` with View `9,25,26`/`239,255,255`, Selection `6,101,101`/`255,255,255`, Button `30,47,50`/`239,255,255`, Window `21,38,40`/`239,255,255`):
  - `test_read_scheme_dark_fixture`: `read_scheme(parse_ini(FIXTURE))["view"] == {"bg": "#09191a", "fg": "#efffff"}`, `["selection"]["bg"] == "#066565"`, `["button"]["bg"] == "#1e2f32"`.
  - `test_parse_color_forms`: the four forms above; `parse_color("abc") is None`.
  - `test_layers_later_wins`: two temp files; later file's `BackgroundNormal` wins, keys only in the earlier one survive.
  - `test_layers_honour_xdg_config_home`: `kdeglobals_layers({"XDG_CONFIG_HOME": "/x"}) == ["/etc/xdg/kdeglobals", "/x/kdedefaults/kdeglobals", "/x/kdeglobals"]`; with `{"HOME": "/h"}` uses `/h/.config`.
  - `test_fallbacks`: ini with only `[Colors:View]` and `[General] AccentColor=1,135,134` → `window == view`, `button == view`, `selection == {"bg": "#018786", "fg": view fg}`.
  - `test_no_files_is_error`: `load_kdeglobals([nonexistent]) is None`.
  - `test_missing_view_is_error`: `read_scheme({}) == {"error": "kdeglobals has no [Colors:View] colors"}`.
- [ ] **Step 2: Run, expect failure (ImportError):** `cd native-host && python3 -I -m unittest discover -s tests -v`
- [ ] **Step 3: Implement** the five functions. Port the parsing rules from `~/Projects/vscode-plasma-theme/src/kdeglobals.ts` (ignore comment lines and `[$i]`-style key flags).
- [ ] **Step 4: Run again, expect all PASS.**
- [ ] **Step 5: Commit** `native-host/` — `feat(native-host): read KDE color scheme from kdeglobals`.

### Task 2: Host — native messaging loop

**Files:**
- Modify: `native-host/kde_colors_host.py`
- Test: `native-host/tests/test_protocol.py`

**Interfaces:**
- Consumes: Task 1 functions.
- Produces:
  - `encode_message(obj) -> bytes` — 4-byte little-endian length + UTF-8 JSON (`separators=(",", ":")`).
  - `class Watcher(paths, read=load_kdeglobals)` with `poll() -> dict | None`: returns the next message to send (`{"type":"colors","colors":{...}}` or `{"type":"error","message":...}`) if the file mtimes changed (or on first call) **and** the message differs from the last one sent; else `None`. Any exception while reading → `None` this tick, state unchanged.
  - `main()` — sends `Watcher.poll()` results every 1 s; a daemon thread reads stdin and exits the process (`os._exit(0)`) on EOF.

- [ ] **Step 1: Write failing tests:**
  - `test_encode_message`: `encode_message({"a":1}) == b'\x07\x00\x00\x00{"a":1}'`.
  - `test_first_poll_sends_colors`, `test_unchanged_file_sends_nothing` (second `poll()` is `None`), `test_touch_without_change_sends_nothing` (bump mtime with `os.utime`, same content → `None`), `test_change_sends_new_colors`.
  - `test_error_then_recovery`: no file → error message; second poll → `None`; file created → colors message.
  - `test_read_error_is_skipped`: `read` raises `OSError` → `None`; next poll with working `read` → colors.
- [ ] **Step 2: Run, expect failure.** Same command as Task 1.
- [ ] **Step 3: Implement**; add `#!/usr/bin/env python3` and `if __name__ == "__main__": main()`; `chmod +x`.
- [ ] **Step 4: Run, expect PASS.** Then smoke test: `printf '' | timeout 3 ./native-host/kde_colors_host.py | head -c 4 | od -An -tu4` prints a positive length.
- [ ] **Step 5: Commit** — `feat(native-host): stream colors over native messaging`.

### Task 3: Stable ID, permission, installer

**Files:**
- Modify: `src/manifest-chrome-mv3.json`
- Create: `native-host/install.sh`, `native-host/uninstall.sh`, `native-host/extension_id.py`
- Test: `native-host/tests/test_extension_id.py`

**Interfaces:**
- Produces: `extension_id.py` CLI — prints the extension ID computed from `"key"` in `src/manifest-chrome-mv3.json` (sha256 of the base64-decoded key, first 32 hex digits mapped `0-f` → `a-p`); importable `extension_id(key_b64: str) -> str`.

- [ ] **Step 1: Generate a key once:** `openssl genrsa 2048 2>/dev/null | openssl rsa -pubout -outform DER 2>/dev/null | base64 -w0`. Add it as `"key"` and add `"nativeMessaging"` to `permissions` in `src/manifest-chrome-mv3.json`. The private key is not kept.
- [ ] **Step 2: Write failing test** `test_extension_id_known_vector`: for a fixed sample key string committed in the test, the ID equals the value computed independently once with `python3 -c` and hardcoded; result matches `^[a-p]{32}$`.
- [ ] **Step 3: Implement `extension_id.py`; run tests, expect PASS.**
- [ ] **Step 4: Write `install.sh`** (bash, `set -euo pipefail`): resolves the absolute host path, `chmod +x`, gets the ID from `extension_id.py`, writes `org.darkreader_kde.host.json` (`name`, `description`, `path`, `"type":"stdio"`, `allowed_origins: ["chrome-extension://<id>/"]`) into `~/.config/google-chrome-beta/NativeMessagingHosts/` (created) and into `google-chrome`/`chromium` only if `~/.config/<browser>` exists; prints each path written. `uninstall.sh` removes those files.
- [ ] **Step 5: Verify:** `bash -n native-host/*.sh`; run `install.sh` with `HOME=$(mktemp -d)` plus `mkdir -p $HOME/.config/chromium` and check both JSON files parse (`python3 -m json.tool`) and point to an existing executable.
- [ ] **Step 6: Build check:** `node tasks/cli.js build --debug --chrome-mv3` and confirm `build/debug/chrome-mv3/manifest.json` contains `key` and `nativeMessaging`. Commit — `feat: stable extension id and native host installer`.

### Task 4: Map KDE colors to a theme patch

**Files:**
- Create: `src/utils/kde-colors.ts`
- Modify: `src/definitions.d.ts` (types below)
- Test: `tests/unit/utils/kde-colors.tests.ts`

**Interfaces:**
- Produces (in `definitions.d.ts`):
  - `interface KdeColorSet { bg: string; fg: string }`
  - `interface KdeColors { view: KdeColorSet; window: KdeColorSet; selection: KdeColorSet; button: KdeColorSet }`
  - `type KdeHostMessage = {type: 'colors'; colors: KdeColors} | {type: 'error'; message: string}`
  - `interface KdeSyncStatus { connected: boolean; error: string | null }`
- Produces (in `src/utils/kde-colors.ts`):
  - `kdeColorsToTheme(colors: KdeColors): Partial<Theme>`
  - `isThemePatchApplied(theme: Theme, patch: Partial<Theme>): boolean` — every key in `patch` equals `theme[key]`.

- [ ] **Step 1: Write failing tests:**
  - dark fixture (`view {bg:'#09191a', fg:'#efffff'}`, selection bg `#066565`, button bg `#1e2f32`) → `toEqual({mode: 1, darkSchemeBackgroundColor: '#09191a', darkSchemeTextColor: '#efffff', darkColorScheme: 'Default', selectionColor: '#066565', scrollbarColor: '#1e2f32'})`.
  - light fixture (view bg `#ffffff`, fg `#232629`, selection `#3daee9`, button `#fcfcfc`) → `mode: 0`, `lightSchemeBackgroundColor: '#ffffff'`, `lightSchemeTextColor: '#232629'`, `lightColorScheme: 'Default'`, and no `darkScheme*` keys.
  - boundary: `#808080` → dark-or-light per `getSRGBLightness(128,128,128) < 0.5` (≈0.502 → light).
  - `isThemePatchApplied`: true after spreading the patch over `DEFAULT_THEME`; false if one field differs.
- [ ] **Step 2: Run, expect failure:** `npx jest --config=tests/unit/jest.config.mjs tests/unit/utils/kde-colors.tests.ts`
- [ ] **Step 3: Implement** using `parse` and `getSRGBLightness` from `src/utils/color.ts`.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `feat: map KDE color scheme to Dark Reader theme`.

### Task 5: `kdeSync` setting

**Files:**
- Modify: `src/definitions.d.ts` (`UserSettings.kdeSync: boolean`, `ExtensionData.kde: KdeSyncStatus`), `src/defaults.ts` (`kdeSync: false`), `src/utils/validation.ts` (`validateProperty(settings, 'kdeSync', isBoolean, DEFAULT_SETTINGS)`), `src/ui/connect/mock.ts` (`kdeSync: false` in settings, `kde: {connected: false, error: null}` in data)
- Test: `tests/unit/utils/validation.tests.ts`

- [ ] **Step 1: Add a failing case** to `validation.tests.ts`: settings with `kdeSync: 'yes'` → one error and `kdeSync` reset to `false`; `kdeSync: true` passes untouched.
- [ ] **Step 2: Run** `npx jest --config=tests/unit/jest.config.mjs tests/unit/utils/validation.tests.ts`, expect FAIL.
- [ ] **Step 3: Make the four edits.**
- [ ] **Step 4: Run the full unit suite** `npm test` and `npx tsc -p src/tsconfig.json --noEmit`; expect PASS / no errors (the `ExtensionData.kde` field will error in `collectData` until Task 6 — add `kde: {connected: false, error: null}` there now as a placeholder).
- [ ] **Step 5: Commit** — `feat: add kdeSync setting`.

### Task 6: Background sync

**Files:**
- Create: `src/background/kde-sync.ts`
- Modify: `src/background/extension.ts`
- Test: `tests/unit/background/kde-sync.tests.ts`

**Interfaces:**
- Consumes: `kdeColorsToTheme`, `isThemePatchApplied`, `KdeHostMessage`, `KdeSyncStatus`.
- Produces:
  ```ts
  interface KdeSyncDeps {
      connect(): chrome.runtime.Port;            // chrome.runtime.connectNative('org.darkreader_kde.host')
      getTheme(): Theme;                         // UserStorage.settings.theme
      applyTheme(patch: Partial<Theme>): void;   // Extension.setTheme
      onStatusChange(status: KdeSyncStatus): void;
      setTimer(fn: () => void, ms: number): unknown; clearTimer(handle: unknown): void;
      setRetryAlarm(on: boolean): void;          // chrome.alarms 'kde-sync-retry', periodInMinutes 5
  }
  class KdeSync { constructor(deps: KdeSyncDeps); start(): void; stop(): void; retry(): void; getStatus(): KdeSyncStatus }
  ```
- Behavior: `start()` connects (idempotent); on `colors` → status `{connected: true, error: null}`, reset backoff, `applyTheme(patch)` only if `!isThemePatchApplied`; on `error` message → status `{connected: true, error: message}`, theme untouched; on disconnect → status `{connected: false, error: chrome.runtime.lastError?.message ?? 'KDE helper disconnected'}`, schedule reconnect after 1 s, 5 s, 30 s, then `setRetryAlarm(true)`; `stop()` disconnects, clears timer and alarm, status `{connected: false, error: null}`; `retry()` (alarm handler) reconnects only if started.

- [ ] **Step 1: Write failing tests** with a fake port (`onMessage`/`onDisconnect` listener arrays, `disconnect` spy) and fake timers:
  - `applies colors from the host` → `applyTheme` called with the Task 4 dark patch.
  - `does not apply unchanged colors` → second identical message, `applyTheme` called once in total.
  - `reports host errors without touching the theme`.
  - `backs off and stops retrying when disabled` → disconnects cause timers of 1000, 5000, 30000 ms, then `setRetryAlarm(true)`; after `stop()` no timer fires a connect, `setRetryAlarm(false)` called, `retry()` does nothing.
- [ ] **Step 2: Run, expect failure:** `npx jest --config=tests/unit/jest.config.mjs tests/unit/background/kde-sync.tests.ts`
- [ ] **Step 3: Implement `kde-sync.ts`.**
- [ ] **Step 4: Wire into `extension.ts`:** create one `KdeSync` (only when `__CHROMIUM_MV3__`, else a no-op); in `start()` after settings load, `if (settings.kdeSync) kdeSync.start()`; in `changeSettings`, start/stop when `kdeSync` flips; in `alarmListener`, call `kdeSync.retry()` for `'kde-sync-retry'`; `onStatusChange` → `Extension.reportChanges()`; `collectData` returns `kde: kdeSync.getStatus()`.
- [ ] **Step 5: Run** `npm test`, `npx tsc -p src/tsconfig.json --noEmit`, `npm run lint`; expect PASS. Commit — `feat: sync theme from KDE helper`.

### Task 7: Popup toggle and status

**Files:**
- Create: `src/ui/popup/theme/controls/kde-sync.tsx`
- Modify: `src/ui/popup/theme/controls/index.tsx` (export `KdeSync`), `src/ui/popup/theme/page/index.tsx`

**Interfaces:**
- Consumes: `settings.kdeSync`, `data.kde`, `actions.changeSettings`.
- Produces: `KdeSync(props: {enabled: boolean; status: KdeSyncStatus; onChange: (enabled: boolean) => void})` — a `ThemeControl` labelled "Colors from KDE" containing a `CheckBox`, and under it one status line: off → nothing; connected without error → "Following your Plasma color scheme"; otherwise → the error text plus "Run native-host/install.sh, then reopen this popup."

- [ ] **Step 1: Implement the control.**
- [ ] **Step 2: In `ColorsGroup`** (pass `viewProps` down from `ThemePage`): render `KdeSync` first. When `settings.kdeSync` is on, do not render `BackgroundColor`, `TextColor`, `Scrollbar`, `SelectionColorEditor`, `ColorSchemeDropDown`; in `MainGroup` render `Scheme` with a disabled state (wrap in an element with `class="kde-locked"`, `pointer-events: none; opacity: 0.5` added to `theme/page/style.less`).
- [ ] **Step 3: Verify** `npx tsc -p src/tsconfig.json --noEmit` and `npm run lint` clean; `node tasks/cli.js build --debug --chrome-mv3` succeeds. The rendered popup is checked by the owner in Task 8 (the browser pane cannot load extensions).
- [ ] **Step 4: Commit** — `feat(popup): Colors from KDE toggle`.

### Task 8: End-to-end check and README

**Files:**
- Create: `native-host/README.md` (install, load unpacked, export/import settings from stock Dark Reader, uninstall, Flatpak not supported)

- [ ] **Step 1:** `node tasks/cli.js build --release --chrome-mv3`; `./native-host/install.sh`.
- [ ] **Step 2 (owner, in Chrome Beta):** disable stock Dark Reader; `chrome://extensions` → Developer mode → Load unpacked `build/release/chrome-mv3`; confirm the shown ID equals `python3 native-host/extension_id.py`.
- [ ] **Step 3 (owner):** turn on "Colors from KDE"; an open page takes background `#09191a`. Change wallpaper (accent from wallpaper) and switch to "My Light Theme": the page recolors within ~2 s and goes light. Turn the toggle off: colors stay, pickers come back.
- [ ] **Step 4:** `top -p $(pgrep -f kde_colors_host)` shows ~0% CPU idle.
- [ ] **Step 5: Commit** README — `docs: KDE colors setup`.
