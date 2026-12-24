<script setup>
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import StatusIcon from '@/Components/StatusIcon.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import EmptyState from '@/Components/EmptyState.vue';

const props = defineProps({ course: Object, topics: Array, untopiced: Array });

const groups = [
    ...props.topics.filter((t) => t.problems.length).map((t) => ({ key: t.id, name: t.name, problems: t.problems })),
    ...(props.untopiced.length ? [{ key: 'other', name: 'Other problems', problems: props.untopiced }] : []),
];
const count = (g) => g.problems.filter((p) => p.status === 'solved').length;
</script>

<template>
    <Head :title="course.code" />
    <AppLayout>
        <Link :href="route('dashboard')" class="mb-4 inline-flex items-center gap-1 text-xs text-muted hover:text-fg">
            <Icon name="arrow-left" :size="14" /> Dashboard
        </Link>
        <div class="mb-8">
            <span class="rounded-md bg-brand/10 px-2 py-0.5 font-mono text-xs font-semibold text-brand">{{ course.code }}</span>
            <h1 class="mt-2 text-2xl font-bold tracking-tight">{{ course.name }}</h1>
            <p v-if="course.description" class="mt-1 max-w-2xl text-muted">{{ course.description }}</p>
        </div>

        <div v-if="groups.length" class="space-y-6">
            <section v-for="g in groups" :key="g.key" class="card overflow-hidden">
                <header class="flex items-center justify-between gap-4 border-b border-line px-5 py-3.5">
                    <h2 class="font-semibold">{{ g.name }}</h2>
                    <div class="flex w-40 items-center gap-3 text-xs text-muted">
                        <ProgressBar :value="count(g)" :max="g.problems.length" class="flex-1" />
                        <span class="whitespace-nowrap">{{ count(g) }}/{{ g.problems.length }}</span>
                    </div>
                </header>
                <ul>
                    <li v-for="p in g.problems" :key="p.id" class="table-row">
                        <Link :href="route('problems.show', p.id)" class="flex items-center gap-4 px-5 py-3">
                            <StatusIcon :status="p.status" />
                            <span class="flex-1 font-medium">{{ p.name }}</span>
                            <DifficultyBadge :name="p.difficulty?.difficulty" />
                        </Link>
                    </li>
                </ul>
            </section>
        </div>
        <div v-else class="card">
            <EmptyState icon="code" title="No problems yet" text="Your instructor has not published any problems for this course." />
        </div>
    </AppLayout>
</template>
