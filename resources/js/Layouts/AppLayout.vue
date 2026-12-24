<script setup>
import { computed } from 'vue';
import { Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import ApplicationLogo from '@/Components/ApplicationLogo.vue';
import Dropdown from '@/Components/Dropdown.vue';
import DropdownLink from '@/Components/DropdownLink.vue';
import Icon from '@/Components/Icon.vue';
import ThemeToggle from '@/Components/ThemeToggle.vue';
import Flash from '@/Components/Flash.vue';

defineProps({
    /** editor-style pages: fill the viewport, no page scroll, no container */
    full: Boolean,
});

const page = usePage();
const user = computed(() => page.props.auth.user);
const initials = computed(() => (user.value?.name ?? '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase());

const links = computed(() => {
    const role = user.value.role;
    if (role === 'faculty') return [{ label: 'My courses', href: () => route('faculty.home'), active: 'faculty.*', icon: 'book' }];
    if (role === 'admin') return [
        { label: 'Admin', href: () => route('admin.dashboard'), active: 'admin.*', icon: 'shield' },
        { label: 'Faculty view', href: () => route('faculty.home'), active: 'faculty.*', icon: 'book' },
        { label: 'Problems', href: () => route('problems.index'), active: 'problems.*', icon: 'list' },
    ];
    return [
        { label: 'Home', href: () => route('dashboard'), active: 'dashboard', icon: 'home' },
        { label: 'Dashboard', href: () => route('progress'), active: 'progress', icon: 'layers' },
        { label: 'Problems', href: () => route('problems.index'), active: 'problems.*', icon: 'list' },
    ];
});
const isActive = (pattern) => route().current(pattern);
</script>

<template>
    <div :class="full ? 'flex h-screen flex-col overflow-hidden' : 'min-h-screen'">
        <header class="sticky top-0 z-40 shrink-0 border-b border-line bg-layer1/95 backdrop-blur">
            <div class="flex h-12 items-center justify-between px-4" :class="!full && 'mx-auto max-w-7xl'">
                <div class="flex items-center gap-6">
                    <Link :href="route('dashboard')"><ApplicationLogo /></Link>
                    <nav class="hidden items-center gap-1 sm:flex">
                        <Link v-for="l in links" :key="l.label" :href="l.href()"
                            class="rounded-md px-3 py-1.5 text-sm font-medium transition"
                            :class="isActive(l.active) ? 'bg-layer2 text-fg' : 'text-muted hover:text-fg'">
                            {{ l.label }}
                        </Link>
                    </nav>
                </div>

                <div class="flex items-center gap-1">
                    <Link v-if="user.is_admin" :href="route('admin.dashboard')" class="btn-ghost btn-sm hidden sm:inline-flex">
                        <Icon name="shield" :size="15" /> Admin
                    </Link>
                    <ThemeToggle />
                    <Dropdown align="right" width="56">
                        <template #trigger>
                            <button class="flex h-8 w-8 items-center justify-center rounded-full bg-brand/15 text-xs font-semibold text-brand ring-1 ring-brand/30 hover:bg-brand/25">
                                <img v-if="user.avatar_image" :src="user.avatar_image" class="h-8 w-8 rounded-full object-cover" alt="" />
                                <span v-else>{{ initials }}</span>
                            </button>
                        </template>
                        <template #content>
                            <div class="border-b border-line px-4 py-2.5">
                                <p class="truncate font-medium text-fg">{{ user.name }}</p>
                                <p class="truncate text-xs text-faint">{{ user.email }}</p>
                            </div>
                            <DropdownLink :href="route('profile.edit')">Profile</DropdownLink>
                            <DropdownLink v-if="user.is_admin" :href="route('admin.dashboard')">Admin panel</DropdownLink>
                            <Link :href="route('logout')" method="post" as="button"
                                class="block w-full px-4 py-2 text-start text-sm text-muted transition hover:bg-layer2 hover:text-fg">
                                Log out
                            </Link>
                        </template>
                    </Dropdown>
                </div>
            </div>
        </header>

        <main :class="full ? 'min-h-0 flex-1' : 'mx-auto max-w-7xl px-4 py-8'">
            <slot />
        </main>
        <Flash />
    </div>
</template>
