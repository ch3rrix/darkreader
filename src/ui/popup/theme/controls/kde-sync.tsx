import {m} from 'malevic';

import type {KdeSyncStatus} from '../../../../definitions';
import {CheckBox} from '../../../controls';
import {kdeStatusText} from '../kde-status';

import ThemeControl from './theme-control';

export function KdeStatus(props: {enabled: boolean; status: KdeSyncStatus}) {
    const line = kdeStatusText(props.enabled, props.status);
    if (!line) {
        return null;
    }
    return (
        <p class={{'kde-status': true, 'kde-status--error': line.isError}}>
            {line.text}
        </p>
    );
}

// Wraps controls that KDE drives while "Colors from KDE" is on.
export function KdeLocked(props: {locked: boolean}, ...children: Malevic.Child[]) {
    if (!props.locked) {
        return <Array>{children}</Array>;
    }
    // inert also blocks keyboard focus, which pointer-events alone does not.
    return <div class="kde-locked" inert title="Follows the KDE color scheme">{children}</div>;
}

export default function KdeSync(props: {enabled: boolean; status: KdeSyncStatus; onChange: (enabled: boolean) => void}) {
    return (
        <Array>
            <ThemeControl label="Colors from KDE">
                <CheckBox
                    checked={props.enabled}
                    onchange={(e: {target: HTMLInputElement}) => props.onChange(e.target.checked)}
                >
                    Follow the Plasma color scheme
                </CheckBox>
            </ThemeControl>
            <KdeStatus enabled={props.enabled} status={props.status} />
        </Array>
    );
}
