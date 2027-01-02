export const STATES = {
    active: { label: 'Active', pane: 'pane-lit' },
    stuck: { label: 'Stuck', pane: 'pane-alert' },
    quiet: { label: 'Quiet', pane: 'pane-half' },
    new: { label: 'Not started', pane: '' },
};
export const paneFor = (status) => ({ solved: 'pane-lit', attempted: 'pane-half' }[status] ?? '');
export const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const WEEK = 7 * 86400 * 1000;
export const thisWeek = (iso) => !!iso && Date.now() - new Date(iso).getTime() < WEEK;
export const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'; };
