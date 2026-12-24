/**
 * route('problems.show', 5) and route().current('admin.students.*').
 * The {name: [path, isGet]} table is printed into the page by the FastAPI backend (window.__routes).
 */
const table = () => window.__routes ?? {};

function build(name, params) {
    const entry = table()[name];
    if (!entry) throw new Error(`Unknown route: ${name}`);

    const positional = params === undefined || params === null ? [] : Array.isArray(params) ? [...params] : typeof params === 'object' ? [] : [params];
    const named = params && !Array.isArray(params) && typeof params === 'object' ? { ...params } : {};

    const path = entry[0].replace(/\{(\w+)\}/g, (_, key) => {
        const alias = key.replace(/_id$/, '');
        let value = positional.shift();
        for (const candidate of [key, alias]) {
            if (candidate in named) {
                value = named[candidate];
                delete named[candidate];
                break;
            }
        }
        if (value === undefined || value === null) throw new Error(`Missing "${key}" for route ${name}`);
        return encodeURIComponent(value);
    });

    const query = new URLSearchParams(Object.entries(named).filter(([, v]) => v !== undefined && v !== null)).toString();
    return query ? `${path}?${query}` : path;
}

function current(pattern) {
    const match = new RegExp(`^${pattern.split('*').map((p) => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*')}$`);
    const here = window.location.pathname.replace(/(.)\/$/, '$1');
    return Object.entries(table()).some(([name, [path, isGet]]) => {
        if (!isGet || !match.test(name)) return false;
        const shape = path.split(/\{\w+\}/).map((p) => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('[^/]+');
        return new RegExp(`^${shape}$`).test(here);
    });
}

export function route(name, params) {
    return name === undefined ? { current } : build(name, params);
}

export const RouteHelper = {
    install(app) {
        app.config.globalProperties.route = route;
    },
};
