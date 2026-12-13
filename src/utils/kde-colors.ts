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
