export const STATES = {
    active: { label: 'This week', pane: 'pane-lit' },
    stuck: { label: 'Stuck', pane: 'pane-alert' },
    quiet: { label: 'Not this week', pane: 'pane-half' },
    new: { label: 'Not started', pane: '' },
};
export const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const thisWeek = (iso) => !!iso && Date.now() - new Date(iso).getTime() < 7 * 86400 * 1000;
