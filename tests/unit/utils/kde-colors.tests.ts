import {DEFAULT_THEME} from '../../../src/defaults';
import type {KdeColors} from '../../../src/definitions';
import {isKdeColors, isThemePatchApplied, kdeColorsToTheme, withForcedScheme} from '../../../src/utils/kde-colors';

function scheme(viewBg: string, viewFg: string, selectionBg: string, buttonBg: string): KdeColors {
    return {
        view: {bg: viewBg, fg: viewFg},
        window: {bg: viewBg, fg: viewFg},
        selection: {bg: selectionBg, fg: '#ffffff'},
        button: {bg: buttonBg, fg: viewFg},
    };
}

test('dark KDE scheme maps to dark mode colors', () => {
    expect(kdeColorsToTheme(scheme('#09191a', '#efffff', '#066565', '#1e2f32'))).toEqual({
        mode: 1,
        darkSchemeBackgroundColor: '#09191a',
        darkSchemeTextColor: '#efffff',
        darkColorScheme: 'Default',
        selectionColor: '#066565',
        scrollbarColor: '#1e2f32',
    });
});

test('light KDE scheme maps to light mode colors', () => {
    expect(kdeColorsToTheme(scheme('#ffffff', '#232629', '#3daee9', '#fcfcfc'))).toEqual({
        mode: 0,
        lightSchemeBackgroundColor: '#ffffff',
        lightSchemeTextColor: '#232629',
        lightColorScheme: 'Default',
        selectionColor: '#3daee9',
        scrollbarColor: '#fcfcfc',
    });
});

test('mid gray just above half lightness counts as light', () => {
    expect(kdeColorsToTheme(scheme('#808080', '#000000', '#3daee9', '#fcfcfc')).mode).toBe(0);
    expect(kdeColorsToTheme(scheme('#7f7f7f', '#ffffff', '#3daee9', '#fcfcfc')).mode).toBe(1);
});

test('isThemePatchApplied compares only patched keys', () => {
    const patch = kdeColorsToTheme(scheme('#09191a', '#efffff', '#066565', '#1e2f32'));
    expect(isThemePatchApplied({...DEFAULT_THEME, ...patch}, patch)).toBe(true);
    expect(isThemePatchApplied({...DEFAULT_THEME, ...patch, selectionColor: 'auto'}, patch)).toBe(false);
    expect(isThemePatchApplied(DEFAULT_THEME, patch)).toBe(false);
});

test('isKdeColors accepts a full scheme', () => {
    expect(isKdeColors(scheme('#09191a', '#efffff', '#066565', '#1e2f32'))).toBe(true);
});

test('isKdeColors rejects missing sets and bad colors', () => {
    const good = scheme('#09191a', '#efffff', '#066565', '#1e2f32');
    expect(isKdeColors(null)).toBe(false);
    expect(isKdeColors({view: good.view})).toBe(false);
    expect(isKdeColors({...good, button: {bg: 'red', fg: '#ffffff'}})).toBe(false);
    expect(isKdeColors({...good, selection: {bg: '#066565'}})).toBe(false);
});

test('forced scheme overrides mode for ordinary themes', () => {
    const light = {...DEFAULT_THEME, mode: 0 as const};
    expect(withForcedScheme(light, 'dark', false).mode).toBe(1);
    expect(withForcedScheme(light, null, false)).toBe(light);
});

test('KDE-driven global theme keeps its own mode', () => {
    const light = {...DEFAULT_THEME, mode: 0 as const};
    expect(withForcedScheme(light, 'dark', true)).toBe(light);
});
