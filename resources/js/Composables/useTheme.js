import { ref } from 'vue';

const theme = ref(typeof localStorage !== 'undefined' ? localStorage.getItem('theme') || 'light' : 'light');

export function useTheme() {
    const apply = (t) => {
        theme.value = t;
        localStorage.setItem('theme', t);
        document.documentElement.classList.toggle('dark', t === 'dark');
        window.dispatchEvent(new CustomEvent('theme-changed', { detail: t }));
    };
    const toggle = () => apply(theme.value === 'dark' ? 'light' : 'dark');
    return { theme, toggle };
}
