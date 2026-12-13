import {kdeStatusText} from '../../../src/ui/popup/theme/kde-status';

test('no status line while KDE colors are off', () => {
    expect(kdeStatusText(false, {connected: false, error: 'whatever'})).toBeNull();
});

test('connected helper says it follows Plasma', () => {
    expect(kdeStatusText(true, {connected: true, error: null})).toEqual({
        text: 'Following your Plasma color scheme',
        isError: false,
    });
});

test('waiting for the first message', () => {
    expect(kdeStatusText(true, {connected: false, error: null})).toEqual({
        text: 'Connecting to the KDE helper…',
        isError: false,
    });
});

test('errors carry the install hint', () => {
    expect(kdeStatusText(true, {connected: false, error: 'Specified native messaging host not found.'})).toEqual({
        text: 'Specified native messaging host not found. Run native-host/install.sh, then reopen this popup.',
        isError: true,
    });
});

test('helper-side errors do not suggest reinstalling', () => {
    expect(kdeStatusText(true, {connected: true, error: 'kdeglobals not found'})).toEqual({
        text: 'KDE helper: kdeglobals not found',
        isError: true,
    });
});
