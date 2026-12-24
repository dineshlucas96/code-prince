<script setup>
import { computed } from 'vue';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import FilterBar from '@/Components/FilterBar.vue';
import StudentTable from '@/Components/StudentTable.vue';
import { useFilters } from '@/Composables/useFilters';

const props = defineProps({ course: Object, students: Object, summary: Object, top: Array, filters: Object, options: Object });

const { f, clear, query } = useFilters(() => route('faculty.course', props.course.id), props.filters, ['search', 'year', 'dept', 'section']);
const opt = (a) => a.map((v) => ({ value: v, label: v }));
const selects = computed(() => [
    { key: 'year', label: 'Year', options: opt(props.options.years) },
    { key: 'dept', label: 'Dept', options: opt(props.options.depts) },
    { key: 'section', label: 'Section', options: opt(props.options.sections) },
]);
const reportUrl = computed(() => route('faculty.report', { course: props.course.id, ...query() }));

const pct = (n, of) => (of ? Math.round((n / of) * 100) : 0);
const bars = computed(() => [
    ['Easy', props.summary.easy, props.summary.problems.easy, 'bg-easy'],
    ['Medium', props.summary.medium, props.summary.problems.medium, 'bg-medium'],
    ['Hard', props.summary.hard, props.summary.problems.hard, 'bg-hard'],
]);
</script>

<template>
    <Head :title="course.code" />
    <AppLayout>
        <Link :href="route('faculty.home')" class="mb-3 inline-flex items-center gap-1 text-xs text-muted hover:text-fg"><Icon name="arrow-left" :size="14" /> My courses</Link>
        <div class="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
                <span class="rounded-md bg-brand/10 px-2 py-0.5 font-mono text-xs font-semibold text-brand">{{ course.code }}</span>
                <h1 class="mt-2 text-2xl font-bold tracking-tight">{{ course.name }}</h1>
            </div>
            <a :href="reportUrl" class="btn-primary"><Icon name="download" :size="16" /> Generate report</a>
        </div>

        <div class="mb-6 grid gap-4 lg:grid-cols-4">
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Students</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.count }}</p></div>
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Active (solved ≥ 1)</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.active }} <span class="text-sm font-normal text-muted">({{ pct(summary.active, summary.count) }}%)</span></p></div>
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Avg solved / student</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.avg }}</p></div>
            <div class="card p-4">
                <p class="text-xs uppercase tracking-wide text-faint">Top students</p>
                <ol class="mt-1 space-y-0.5 text-sm">
                    <li v-for="t in top.slice(0, 3)" :key="t.id" class="flex justify-between gap-2"><span class="truncate">{{ t.rank }}. {{ t.name }}</span><b class="tabular-nums">{{ t.total }}</b></li>
                    <li v-if="!top.length" class="text-muted">—</li>
                </ol>
            </div>
        </div>

        <div class="card mb-6 p-5">
            <h2 class="mb-3 text-sm font-semibold">Solved vs. available (all filtered students combined)</h2>
            <div class="grid gap-4 sm:grid-cols-3">
                <div v-for="[label, solved, total, color] in bars" :key="label">
                    <div class="mb-1 flex justify-between text-xs text-muted"><span>{{ label }}</span><span>{{ solved }} solves · {{ total }} problems</span></div>
                    <div class="h-1.5 overflow-hidden rounded-full bg-layer3"><div class="h-full rounded-full" :class="color" :style="{ width: Math.min(100, pct(solved, total * Math.max(summary.count, 1))) + '%' }"></div></div>
                </div>
            </div>
        </div>

        <FilterBar :f="f" :selects="selects" @clear="clear" />
        <StudentTable :students="students" />
    </AppLayout>
</template>
