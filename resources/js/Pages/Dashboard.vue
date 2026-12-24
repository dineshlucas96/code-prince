<script setup>
import { computed } from 'vue';
import { Head, Link, usePage } from '@inertiajs/vue3';
import { route } from 'ziggy-js';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import EmptyState from '@/Components/EmptyState.vue';
import { LANGUAGES, statusMeta, timeAgo } from '@/Composables/submission';

const props = defineProps({ courses: Array, recent: Array });

const name = usePage().props.auth.user.name.split(' ')[0];
const totals = computed(() => ({
    solved: props.courses.reduce((a, c) => a + c.solved, 0),
    total: props.courses.reduce((a, c) => a + c.total, 0),
}));
</script>

<template>
    <Head title="Dashboard" />
    <AppLayout>
        <div class="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
                <h1 class="text-2xl font-bold tracking-tight">Hi, {{ name }}</h1>
                <p class="mt-1 text-muted">
                    You have solved <span class="font-semibold text-fg">{{ totals.solved }}</span> of {{ totals.total }} problems across your courses.
                </p>
            </div>
            <Link :href="route('problems.index')" class="btn-primary"><Icon name="list" :size="16" /> Browse all problems</Link>
        </div>

        <div class="grid gap-8 lg:grid-cols-3">
            <section class="lg:col-span-2">
                <h2 class="mb-3 text-sm font-semibold uppercase tracking-wide text-faint">My courses</h2>

                <div v-if="courses.length" class="grid gap-4 sm:grid-cols-2">
                    <Link v-for="c in courses" :key="c.id" :href="route('courses.show', c.id)"
                        class="card group block p-5 transition hover:border-brand/50 hover:shadow-pop">
                        <div class="flex items-start justify-between">
                            <span class="rounded-md bg-brand/10 px-2 py-0.5 font-mono text-xs font-semibold text-brand">{{ c.code }}</span>
                            <Icon name="chevron-right" :size="16" class="text-faint transition group-hover:translate-x-0.5 group-hover:text-brand" />
                        </div>
                        <h3 class="mt-3 font-semibold">{{ c.name }}</h3>
                        <p v-if="c.description" class="mt-1 line-clamp-2 text-muted">{{ c.description }}</p>
                        <div class="mt-5">
                            <div class="mb-1.5 flex justify-between text-xs text-muted">
                                <span>Progress</span><span>{{ c.solved }} / {{ c.total }} solved</span>
                            </div>
                            <ProgressBar :value="c.solved" :max="c.total" />
                        </div>
                    </Link>
                </div>
                <div v-else class="card">
                    <EmptyState icon="book" title="You are not enrolled in any course yet"
                        text="Your instructor adds students to courses using their university email. Check back once you have been enrolled." />
                </div>
            </section>

            <section>
                <h2 class="mb-3 text-sm font-semibold uppercase tracking-wide text-faint">Recent submissions</h2>
                <div class="card divide-y divide-line">
                    <Link v-for="s in recent" :key="s.id" :href="route('problems.show', s.problem_id)"
                        class="block px-4 py-3 transition hover:bg-layer2/60">
                        <p class="truncate font-medium">{{ s.problem?.name }}</p>
                        <p class="mt-0.5 flex items-center gap-2 text-xs">
                            <span :class="statusMeta(s.status).cls" class="font-medium">{{ statusMeta(s.status).label }}</span>
                            <span class="text-faint">· {{ LANGUAGES[s.language_id] }} · {{ timeAgo(s.created_at) }}</span>
                        </p>
                    </Link>
                    <EmptyState v-if="!recent.length" icon="history" title="No submissions yet" text="Solve your first problem to see it here." />
                </div>
            </section>
        </div>
    </AppLayout>
</template>
