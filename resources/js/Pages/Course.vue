<script setup>
import { computed } from 'vue';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import EmptyState from '@/Components/EmptyState.vue';
import Icon from '@/Components/Icon.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import StatusIcon from '@/Components/StatusIcon.vue';
import { count } from '@/Composables/activity';

const props = defineProps({ course: Object, topics: Array, untopiced: Array, next: Object });

const groups = computed(() => [
    ...props.topics.filter((t) => t.problems.length).map((t) => ({ key: t.id, name: t.name, problems: t.problems })),
    ...(props.untopiced.length ? [{ key: 'other', name: 'Other problems', problems: props.untopiced }] : []),
]);
const solved = (list) => list.filter((p) => p.status === 'solved').length;
const all = computed(() => [...new Map(groups.value.flatMap((g) => g.problems).map((p) => [p.id, p])).values()]);
</script>

<template>
    <Head :title="course.code" />
    <AppLayout>
        <Link :href="route('dashboard')" class="back-link"><Icon name="arrow-left" :size="15" /> My courses</Link>
        <p class="code-tag">{{ course.code }}</p>
        <h1 class="page-title mt-1">{{ course.name }}</h1>
        <p v-if="course.description" class="mt-2 max-w-[60ch] text-muted sm:text-lg">{{ course.description }}</p>

        <div v-if="groups.length" class="mt-8 grid items-start gap-x-14 gap-y-10 lg:grid-cols-[1fr_17rem]">
            <aside class="lg:sticky lg:top-24 lg:order-last">
                <p class="text-muted"><span class="text-4xl font-semibold text-fg tabular-nums">{{ solved(all) }}</span> of {{ all.length }} solved</p>
                <ProgressBar class="mt-3" :value="solved(all)" :max="all.length" />
                <template v-if="next">
                    <p class="mt-6 text-sm text-muted">{{ next.started ? 'Unfinished' : 'Next problem' }}</p>
                    <p class="text-lg font-semibold leading-tight">{{ next.name }}</p>
                    <Link :href="route('problems.show', next.id)" class="btn-primary mt-3 w-full">{{ next.started ? 'Continue' : 'Start' }}</Link>
                </template>
            </aside>

            <div class="min-w-0 space-y-10">
                <section v-for="g in groups" :key="g.key">
                    <div class="mb-3 flex items-baseline justify-between gap-4">
                        <h2 class="section-title">{{ g.name }}</h2>
                        <p class="text-sm text-muted">{{ solved(g.problems) }} of {{ g.problems.length }}</p>
                    </div>
                    <ul class="sheet">
                        <li v-for="p in g.problems" :key="p.id" class="ruled">
                            <Link :href="route('problems.show', p.id)" class="group grid grid-cols-[1.25rem_1fr_auto] items-center gap-x-3 px-3 py-3 transition-colors hover:bg-layer2/60">
                                <StatusIcon :status="p.status" />
                                <span class="min-w-0"><span class="block text-base font-medium group-hover:text-brand">{{ p.name }}</span>
                                    <span class="text-sm text-muted">Solved by {{ count(p.solved_by, 'student') }}</span></span>
                                <DifficultyBadge :name="p.difficulty?.difficulty" />
                            </Link>
                        </li>
                    </ul>
                </section>
            </div>
        </div>
        <div v-else class="sheet mt-10">
            <EmptyState title="No problems yet" text="Nothing has been published for this course so far." />
        </div>
    </AppLayout>
</template>
