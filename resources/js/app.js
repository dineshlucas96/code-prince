import './bootstrap';
import '@fontsource-variable/source-sans-3';
import '@fontsource-variable/source-code-pro';
import '../css/app.css';

import { createApp, h } from 'vue';
import { createInertiaApp } from '@inertiajs/vue3';
import { inview } from './Composables/motion';
import { RouteHelper, route } from './route';

window.route = route; // some components call route() in <script> without importing it

const appName = window.__appName || 'Code Prince';
const pages = import.meta.glob('./Pages/**/*.vue');

createInertiaApp({
    title: (title) => `${title} | ${appName}`,
    resolve: (name) => pages[`./Pages/${name}.vue`](),
    setup({ el, App, props, plugin }) {
        return createApp({ render: () => h(App, props) })
            .use(plugin)
            .use(RouteHelper)
            .directive('inview', inview)
            .mount(el);
    },
    progress: {
        color: '#FFD91A',
    },
});
