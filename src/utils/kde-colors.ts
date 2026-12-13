import type {KdeColors, Theme} from '../definitions';

import {getSRGBLightness, parse} from './color';

function isDark(color: string): boolean {
    const rgb = parse(color);
    if (!rgb) {
        return true;
    }
    return getSRGBLightness(rgb.r, rgb.g, rgb.b) < 0.5;
}

// Maps the active KDE Plasma color scheme to the global Dark Reader theme.
// Light/dark follows the KDE View background.
export function kdeColorsToTheme(colors: KdeColors): Partial<Theme> {
    const common: Partial<Theme> = {
        selectionColor: colors.selection.bg,
        scrollbarColor: colors.button.bg,
    };
    if (isDark(colors.view.bg)) {
        return {
            mode: 1,
            darkSchemeBackgroundColor: colors.view.bg,
            darkSchemeTextColor: colors.view.fg,
            darkColorScheme: 'Default',
            ...common,
        };
    }
    return {
        mode: 0,
        lightSchemeBackgroundColor: colors.view.bg,
        lightSchemeTextColor: colors.view.fg,
        lightColorScheme: 'Default',
        ...common,
    };
}

export function isThemePatchApplied(theme: Theme, patch: Partial<Theme>): boolean {
    return (Object.keys(patch) as Array<keyof Theme>).every((key) => theme[key] === patch[key]);
}

const HEX_COLOR = /^#[0-9a-f]{6}$/i;
const KDE_COLOR_SETS: Array<keyof KdeColors> = ['view', 'window', 'selection', 'button'];

// The helper is a separate program: check what it sends before using it.
export function isKdeColors(value: unknown): value is KdeColors {
    if (!value || typeof value !== 'object') {
        return false;
    }
    return KDE_COLOR_SETS.every((name) => {
        const set = (value as Record<string, unknown>)[name] as Record<string, unknown> | undefined;
        return Boolean(set) && typeof set === 'object' &&
            typeof set!.bg === 'string' && HEX_COLOR.test(set!.bg) &&
            typeof set!.fg === 'string' && HEX_COLOR.test(set!.fg);
    });
}

// Dark Reader's "switch scheme" automation forces light/dark per tab. When the
// global theme follows KDE, KDE decides light/dark instead.
export function withForcedScheme(theme: Theme, forced: 'dark' | 'light' | null, kdeDriven: boolean): Theme {
    if (!forced || kdeDriven) {
        return theme;
    }
    return {...theme, mode: forced === 'dark' ? 1 : 0};
}
