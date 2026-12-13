import {KdeSync} from '../../../src/background/kde-sync';
import type {KdeSyncDeps} from '../../../src/background/kde-sync';
import {DEFAULT_THEME} from '../../../src/defaults';
import type {KdeColors, KdeHostMessage, KdeSyncStatus, Theme} from '../../../src/definitions';

const DARK: KdeColors = {
    view: {bg: '#09191a', fg: '#efffff'},
    window: {bg: '#152628', fg: '#efffff'},
    selection: {bg: '#066565', fg: '#ffffff'},
    button: {bg: '#1e2f32', fg: '#efffff'},
};

class FakePort {
    messageListeners: Array<(m: KdeHostMessage) => void> = [];
    disconnectListeners: Array<() => void> = [];
    disconnected = false;
    onMessage = {addListener: (fn: (m: KdeHostMessage) => void) => this.messageListeners.push(fn)};
    onDisconnect = {addListener: (fn: () => void) => this.disconnectListeners.push(fn)};
    disconnect() {
        this.disconnected = true;
    }
    send(m: KdeHostMessage) {
        this.messageListeners.forEach((fn) => fn(m));
    }
    drop() {
        this.disconnectListeners.forEach((fn) => fn());
    }
}

function setup() {
    let theme: Theme = {...DEFAULT_THEME};
    const ports: FakePort[] = [];
    const timers: Array<{fn: () => void; ms: number; cleared: boolean}> = [];
    const statuses: KdeSyncStatus[] = [];
    const alarm: boolean[] = [];
    const applied: Array<Partial<Theme>> = [];
    let lastError: string | undefined = 'Specified native messaging host not found.';
    const deps: KdeSyncDeps = {
        connect: () => {
            const p = new FakePort();
            ports.push(p);
            return p as unknown as chrome.runtime.Port;
        },
        getLastError: () => lastError,
        getTheme: () => theme,
        applyTheme: (patch) => {
            applied.push(patch);
            theme = {...theme, ...patch};
        },
        onStatusChange: (s) => statuses.push(s),
        setTimer: (fn, ms) => {
            const t = {fn, ms, cleared: false};
            timers.push(t);
            return t;
        },
        clearTimer: (t) => {
            (t as {cleared: boolean}).cleared = true;
        },
        setRetryAlarm: (on) => alarm.push(on),
    };
    const fire = () => {
        const t = timers.filter((x) => !x.cleared).pop()!;
        t.cleared = true;
        t.fn();
    };
    return {sync: new KdeSync(deps), ports, timers, statuses, alarm, applied, fire, setLastError: (e?: string) => (lastError = e)};
}

test('applies colors from the host', () => {
    const {sync, ports, applied} = setup();
    sync.start();
    ports[0].send({type: 'colors', colors: DARK});
    expect(applied).toEqual([{
        mode: 1,
        darkSchemeBackgroundColor: '#09191a',
        darkSchemeTextColor: '#efffff',
        darkColorScheme: 'Default',
        selectionColor: '#066565',
        scrollbarColor: '#1e2f32',
    }]);
    expect(sync.getStatus()).toEqual({connected: true, error: null});
});

test('start is idempotent', () => {
    const {sync, ports} = setup();
    sync.start();
    sync.start();
    expect(ports.length).toBe(1);
});

test('does not apply unchanged colors', () => {
    const {sync, ports, applied} = setup();
    sync.start();
    ports[0].send({type: 'colors', colors: DARK});
    ports[0].send({type: 'colors', colors: DARK});
    expect(applied.length).toBe(1);
});

test('reports host errors without touching the theme', () => {
    const {sync, ports, applied, statuses} = setup();
    sync.start();
    ports[0].send({type: 'error', message: 'kdeglobals not found'});
    expect(applied).toEqual([]);
    expect(statuses[statuses.length - 1]).toEqual({connected: true, error: 'kdeglobals not found'});
});

test('reports a missing host on disconnect', () => {
    const {sync, ports} = setup();
    sync.start();
    ports[0].drop();
    expect(sync.getStatus()).toEqual({connected: false, error: 'Specified native messaging host not found.'});
});

test('backs off and stops retrying when disabled', () => {
    const {sync, ports, timers, alarm, fire} = setup();
    sync.start();
    ports[0].drop();
    expect(timers[0].ms).toBe(1000);
    fire();
    expect(ports.length).toBe(2);
    ports[1].drop();
    expect(timers[1].ms).toBe(5000);
    fire();
    ports[2].drop();
    expect(timers[2].ms).toBe(30000);
    fire();
    ports[3].drop();
    expect(timers.length).toBe(3);
    expect(alarm).toEqual([true]);

    sync.retry();
    expect(ports.length).toBe(5);

    sync.stop();
    expect(ports[4].disconnected).toBe(true);
    expect(alarm).toEqual([true, false]);
    expect(sync.getStatus()).toEqual({connected: false, error: null});
    sync.retry();
    expect(ports.length).toBe(5);
});

test('stop cancels a pending reconnect', () => {
    const {sync, ports, timers} = setup();
    sync.start();
    ports[0].drop();
    sync.stop();
    expect(timers[0].cleared).toBe(true);
});

test('colors reset the backoff', () => {
    const {sync, ports, timers, fire} = setup();
    sync.start();
    ports[0].drop();
    fire();
    ports[1].send({type: 'colors', colors: DARK});
    ports[1].drop();
    expect(timers[1].ms).toBe(1000);
});
