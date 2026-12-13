import type {KdeSyncStatus} from '../../../definitions';

export interface KdeStatusLine {
    text: string;
    isError: boolean;
}

export function kdeStatusText(enabled: boolean, status: KdeSyncStatus): KdeStatusLine | null {
    if (!enabled) {
        return null;
    }
    if (status.error && status.connected) {
        return {text: `KDE helper: ${status.error}`, isError: true};
    }
    if (status.error) {
        const error = status.error.replace(/\.?\s*$/, '.');
        return {text: `${error} Run native-host/install.sh, then reopen this popup.`, isError: true};
    }
    if (status.connected) {
        return {text: 'Following your Plasma color scheme', isError: false};
    }
    return {text: 'Connecting to the KDE helper…', isError: false};
}
