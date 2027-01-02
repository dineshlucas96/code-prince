<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import { useMarker } from '@/Composables/motion';
import ApplicationLogo from '@/Components/ApplicationLogo.vue';
import BottomNav from '@/Components/BottomNav.vue';
import ConfirmDialog from '@/Components/ConfirmDialog.vue';
import Dropdown from '@/Components/Dropdown.vue';
import DropdownLink from '@/Components/DropdownLink.vue';
import ThemeToggle from '@/Components/ThemeToggle.vue';
import Flash from '@/Components/Flash.vue';

const props = defineProps({
    /** editor-style pages: fill the viewport, no page scroll, no container */
    full: Boolean,
});

const page = usePage();
const user = computed(() => page.props.auth.user);
const initials = computed(() => (user.value?.name ?? '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase());

const links = computed(() => {
    const role = user.value.role;
    if (role === 'faculty') return [{ label: 'My courses', href: route('faculty.home'), active: 'faculty.*' }];
    if (role === 'admin') return [
        { label: 'Admin', href: route('admin.dashboard'), active: 'admin.*', icon: 'home' },
        { label: 'Faculty view', href: route('faculty.home'), active: 'faculty.*', icon: 'users' },
        { label: 'Problems', href: route('problems.index'), active: 'problems.*', icon: 'list' },
    ];
    return [
        { label: 'Courses', href: route('dashboard'), active: ['dashboard', 'courses.*'], icon: 'book' },
        { label: 'Problems', href: route('problems.index'), active: 'problems.*', icon: 'list' },
        { label: 'Progress', href: route('progress'), active: 'progress', icon: 'chart' },
    ];
});
const nav = useMarker('main');
const isActive = (patterns) => [].concat(patterns).some((p) => route().current(p));
const tabs = computed(() => (props.full || links.value.length < 2 ? [] : links.value.map((l) => ({ ...l, current: isActive(l.active) }))));

// Full-height pages follow the visible area, so the on-screen keyboard (iOS overlays it) never covers their bottom bar.
const height = ref(null);
const vv = window.visualViewport;
const fit = () => {
    if (vv.scale > 1.05) return;      // pinch zoom, not a keyboard
    height.value = window.matchMedia('(pointer: coarse)').matches ? `${vv.height}px` : null;
    window.scrollTo(0, 0);
};
onMounted(() => { if (props.full && vv) { vv.addEventListener('resize', fit); fit(); } });
onBeforeUnmount(() => vv?.removeEventListener('resize', fit));
</script>

<template>
    <div :class="full ? 'flex h-dvh flex-col overflow-hidden' : 'min-h-screen'" :style="full && height ? { height } : undefined">
        <header class="on-chrome sticky top-0 z-40 shrink-0 bg-chrome text-white">
            <div class="flex items-center gap-x-8 px-4 sm:px-6" :class="!full && 'mx-auto max-w-6xl'">
                <Link :href="route('dashboard')" class="py-2 sm:py-2.5"><ApplicationLogo /></Link>
                <nav ref="nav" class="relative hidden self-stretch sm:flex" aria-label="Main">
                    <span data-marker class="pointer-events-none absolute bottom-0 h-[3px] bg-sun" aria-hidden="true"></span>
                    <Link v-for="l in links" :key="l.label" :href="l.href" :aria-current="isActive(l.active) ? 'page' : undefined"
                        class="flex items-center whitespace-nowrap px-3 py-1.5 text-base font-medium transition-colors"
                        :class="isActive(l.active) ? 'text-white' : 'text-white/75 hover:text-white'">
                        {{ l.label }}
                    </Link>
                </nav>

                <div class="ml-auto flex items-center gap-1">
                    <ThemeToggle />
                    <Dropdown align="right" width="64">
                        <template #trigger>
                            <button type="button" aria-label="Account menu" class="flex h-11 w-11 items-center justify-center overflow-hidden border-[4px] border-chrome bg-clip-padding rounded-full bg-white text-xs font-semibold text-[#102a80]">
                                <img v-if="user.avatar_image" :src="user.avatar_image" class="h-full w-full object-cover" alt="" />
                                <span v-else>{{ initials }}</span>
                            </button>
                        </template>
                        <template #content>
                            <div class="mb-1 border-b border-line px-4 pb-3 pt-2">
                                <p class="truncate font-medium">{{ user.name }}</p>
                                <p class="truncate text-xs text-faint">{{ user.email }}</p>
                            </div>
                            <DropdownLink :href="route('profile.edit')">Profile and password</DropdownLink>
                            <Link :href="route('logout')" method="post" as="button"
                                class="block w-full px-4 py-2 text-start text-sm text-muted transition hover:bg-layer2 hover:text-fg">
                                Log out
                            </Link>
                        </template>
                    </Dropdown>
                </div>
            </div>
        </header>

        <slot name="banner" />
        <main :class="full ? 'min-h-0 flex-1' : 'enter mx-auto max-w-6xl px-4 pb-28 pt-6 sm:px-6 sm:pb-20 sm:pt-10'">
            <slot />
        </main>
        <BottomNav v-if="tabs.length" :links="tabs" class="sm:hidden" />
        <Flash />
        <ConfirmDialog />
    </div>
</template>
