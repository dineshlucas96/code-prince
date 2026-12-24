<script setup>
import { Head, Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import EmptyState from '@/Components/EmptyState.vue';

defineProps({ courses: Array });
const name = usePage().props.auth.user.name;
</script>

<template>
    <Head title="My courses" />
    <AppLayout>
        <div class="mb-8">
            <h1 class="text-2xl font-bold tracking-tight">Welcome, {{ name }}</h1>
            <p class="mt-1 text-muted">Pick a course to see how your students are doing.</p>
        </div>

        <div v-if="courses.length" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Link v-for="c in courses" :key="c.id" :href="route('faculty.course', c.id)"
                class="card group block p-5 transition hover:border-brand/50 hover:shadow-pop">
                <div class="flex items-start justify-between">
                    <span class="rounded-md bg-brand/10 px-2 py-0.5 font-mono text-xs font-semibold text-brand">{{ c.code }}</span>
                    <Icon name="chevron-right" :size="16" class="text-faint transition group-hover:translate-x-0.5 group-hover:text-brand" />
                </div>
                <h3 class="mt-3 font-semibold">{{ c.name }}</h3>
                <div class="mt-2 flex flex-wrap gap-1">
                    <span v-for="(k, i) in c.classes" :key="i" class="rounded-md bg-layer2 px-2 py-0.5 text-xs text-muted">{{ k }}</span>
                </div>
                <div class="mt-5 flex gap-6 text-sm">
                    <div><p class="text-lg font-bold tabular-nums">{{ c.students }}</p><p class="text-xs text-faint">students</p></div>
                    <div><p class="text-lg font-bold tabular-nums">{{ c.problems }}</p><p class="text-xs text-faint">problems</p></div>
                </div>
            </Link>
        </div>
        <div v-else class="card">
            <EmptyState icon="book" title="No courses are mapped to you yet" text="Ask the administrator to include you in the faculty sheet." />
        </div>
    </AppLayout>
</template>
