<script setup>
import { computed } from 'vue';
import { Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import ApplicationLogo from '@/Components/ApplicationLogo.vue';
import Icon from '@/Components/Icon.vue';
import ThemeToggle from '@/Components/ThemeToggle.vue';
import Flash from '@/Components/Flash.vue';

defineProps({ title: String, subtitle: String });

const user = computed(() => usePage().props.auth.user);
const nav = [
    { label: 'Overview', icon: 'home', href: () => route('admin.dashboard'), active: 'admin.dashboard' },
    { label: 'Students', icon: 'users', href: () => route('admin.students.index'), active: 'admin.students.*' },
    { label: 'Faculty', icon: 'shield', href: () => route('admin.faculty.index'), active: 'admin.faculty.*' },
    { label: 'Courses', icon: 'book', href: () => route('admin.courses.index'), active: 'admin.courses.*' },
    { label: 'Problems', icon: 'code', href: () => route('admin.problems.index'), active: 'admin.problems.*' },
];
const isActive = (p) => route().current(p);
</script>

<template>
    <div class="flex min-h-screen">
        <aside class="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-line bg-layer1 md:flex">
            <div class="flex h-14 items-center border-b border-line px-5">
                <Link :href="route('admin.dashboard')"><ApplicationLogo /></Link>
            </div>
            <p class="px-5 pb-2 pt-5 text-[11px] font-semibold uppercase tracking-wider text-faint">Administration</p>
            <nav class="flex-1 space-y-0.5 px-3">
                <Link v-for="n in nav" :key="n.label" :href="n.href()"
                    class="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition"
                    :class="isActive(n.active) ? 'bg-brand/10 text-brand' : 'text-muted hover:bg-layer2 hover:text-fg'">
                    <Icon :name="n.icon" :size="17" /> {{ n.label }}
                </Link>
            </nav>
            <div class="space-y-1 border-t border-line p-3">
                <Link :href="route('dashboard')" class="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted transition hover:bg-layer2 hover:text-fg">
                    <Icon name="arrow-left" :size="17" /> Student view
                </Link>
                <Link :href="route('logout')" method="post" as="button" class="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted transition hover:bg-layer2 hover:text-fg">
                    <Icon name="logout" :size="17" /> Log out
                </Link>
            </div>
        </aside>

        <div class="min-w-0 flex-1">
            <header class="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-layer1/95 px-6 backdrop-blur">
                <div class="min-w-0">
                    <h1 class="truncate text-base font-semibold">{{ title }}</h1>
                    <p v-if="subtitle" class="truncate text-xs text-faint">{{ subtitle }}</p>
                </div>
                <div class="flex items-center gap-2">
                    <slot name="actions" />
                    <ThemeToggle />
                    <span class="hidden text-xs text-muted sm:block">{{ user.name }}</span>
                </div>
            </header>
            <main class="mx-auto max-w-6xl p-6"><slot /></main>
        </div>
        <Flash />
    </div>
</template>
