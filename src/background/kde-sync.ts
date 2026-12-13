import type {KdeHostMessage, KdeSyncStatus, Theme} from '../definitions';
import {isKdeColors, isThemePatchApplied, kdeColorsToTheme} from '../utils/kde-colors';

export const KDE_HOST_NAME = 'org.darkreader_kde.host';
export const KDE_RETRY_ALARM_NAME = 'kde-sync-retry';

const RETRY_DELAYS_MS = [1000, 5000, 30000];
const DISCONNECTED = 'KDE helper disconnected';
const UNEXPECTED_MESSAGE = 'Unexpected message from the KDE helper';

export interface KdeSyncDeps {
    connect(): chrome.runtime.Port;
    getLastError(): string | undefined;
    getTheme(): Theme;
    applyTheme(patch: Partial<Theme>): void;
    onStatusChange(status: KdeSyncStatus): void;
    setTimer(fn: () => void, ms: number): unknown;
    clearTimer(handle: unknown): void;
    setRetryAlarm(on: boolean): void;
}

// Keeps a native messaging port to the KDE helper while "Colors from KDE" is on
// and applies the colors it sends to the global theme.
export class KdeSync {
    private deps: KdeSyncDeps;
    private started = false;
    private port: chrome.runtime.Port | null = null;
    private timer: unknown = null;
    private retries = 0;
    private gotMessage = false;
    private status: KdeSyncStatus = {connected: false, error: null};

    constructor(deps: KdeSyncDeps) {
        this.deps = deps;
    }

    start(): void {
        if (this.started) {
            return;
        }
        this.started = true;
        this.retries = 0;
        this.connect();
    }

    stop(): void {
        this.started = false;
        this.clearTimer();
        // The alarm may come from an earlier service worker instance: always clear it.
        this.deps.setRetryAlarm(false);
        if (this.port) {
            const port = this.port;
            this.port = null;
            port.disconnect();
        }
        this.setStatus({connected: false, error: null});
    }

    retry(): void {
        if (this.started && !this.port) {
            this.connect();
        }
    }

    getStatus(): KdeSyncStatus {
        return this.status;
    }

    private connect() {
        this.clearTimer();
        let port: chrome.runtime.Port;
        try {
            port = this.deps.connect();
        } catch (err) {
            this.onDisconnect(String(err));
            return;
        }
        this.port = port;
        this.gotMessage = false;
        port.onMessage.addListener((message: KdeHostMessage) => {
            if (this.port === port) {
                this.onMessage(message);
            }
        });
        port.onDisconnect.addListener(() => {
            if (this.port === port) {
                this.port = null;
                this.onDisconnect(this.deps.getLastError() || DISCONNECTED);
            }
        });
    }

    private onMessage(message: KdeHostMessage) {
        this.retries = 0;
        if (!this.gotMessage) {
            // Connected for real: drop the safety-net alarm, whoever set it.
            this.gotMessage = true;
            this.deps.setRetryAlarm(false);
        }
        if (message && message.type === 'error' && typeof message.message === 'string') {
            this.setStatus({connected: true, error: message.message});
            return;
        }
        if (!message || message.type !== 'colors' || !isKdeColors(message.colors)) {
            this.setStatus({connected: true, error: UNEXPECTED_MESSAGE});
            return;
        }
        this.setStatus({connected: true, error: null});
        const patch = kdeColorsToTheme(message.colors);
        if (!isThemePatchApplied(this.deps.getTheme(), patch)) {
            this.deps.applyTheme(patch);
        }
    }

    private onDisconnect(error: string) {
        this.setStatus({connected: false, error});
        if (!this.started) {
            return;
        }
        // A service worker without an open port may be stopped before a short
        // timer fires, so the alarm is the safety net from the first failure on.
        if (this.retries === 0) {
            this.deps.setRetryAlarm(true);
        }
        if (this.retries < RETRY_DELAYS_MS.length) {
            const delay = RETRY_DELAYS_MS[this.retries++];
            this.timer = this.deps.setTimer(() => {
                this.timer = null;
                this.retry();
            }, delay);
        } else {
            this.retries++;
        }
    }

    private clearTimer() {
        if (this.timer !== null) {
            this.deps.clearTimer(this.timer);
            this.timer = null;
        }
    }

    private setStatus(status: KdeSyncStatus) {
        if (status.connected === this.status.connected && status.error === this.status.error) {
            return;
        }
        this.status = status;
        this.deps.onStatusChange(status);
    }
}
