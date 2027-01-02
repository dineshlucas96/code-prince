<script setup>
import { computed, nextTick, ref } from 'vue';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import ClassBuilding from '@/Components/ClassBuilding.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import FilterBar from '@/Components/FilterBar.vue';
import StatStrip from '@/Components/StatStrip.vue';
import StateLegend from '@/Components/StateLegend.vue';
import StuckList from '@/Components/StuckList.vue';
import StudentTable from '@/Components/StudentTable.vue';
import { count } from '@/Composables/activity';
import { useFilters } from '@/Composables/useFilters';

const props = defineProps({ course: Object, students: Object, activity: Object, filters: Object, options: Object });

const { f, clear, query } = useFilters(() => route('faculty.course', props.course.id), props.filters, ['search', 'year', 'dept', 'section']);
const opt = (a) => a.map((v) => ({ value: v, label: v }));
const selects = computed(() => [
    { key: 'year', label: 'Year', options: opt(props.options.years) },
    { key: 'dept', label: 'Dept', options: opt(props.options.depts) },
    { key: 'section', label: 'Section', options: opt(props.options.sections) },
]);
const reportUrl = computed(() => route('faculty.report', { course: props.course.id, ...query() }));

const total = computed(() => props.activity.people.length);
const stats = computed(() => [
    { label: 'Worked this week', value: props.activity.worked, note: `of ${total.value}` },
    { label: 'Stuck on a problem', value: props.activity.counts.stuck, cls: props.activity.counts.stuck ? 'text-danger' : '' },
    { label: 'Quiet this week', value: props.activity.counts.quiet },
    { label: 'Not started', value: props.activity.counts.new },
]);

// Hardest first: the lowest share of those who tried it have solved it
const LEVEL = { 1: 'Easy', 2: 'Medium', 3: 'Hard' };
const tried = computed(() => props.activity.problems.filter((p) => p.tried).sort((a, b) => a.solved / a.tried - b.solved / b.tried || b.tried - a.tried));
const untried = computed(() => props.activity.problems.filter((p) => !p.tried));
const showAll = ref(false);
const share = (n) => `${(n / Math.max(1, total.value)) * 100}%`;

const table = ref(null);
const find = async (p) => { f.search = p.reg_no || p.name; await nextTick(); table.value.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
</script>

<template>
    <Head :title="course.code" />
    <AppLayout>
        <Link :href="route('faculty.home')" class="back-link"><Icon name="arrow-left" :size="15" /> My courses</Link>
        <div class="flex flex-wrap items-end justify-between gap-4">
            <div>
                <p class="code-tag">{{ course.code }}</p>
                <h1 class="page-title mt-1">{{ course.name }}</h1>
            </div>
            <a :href="reportUrl" class="btn-secondary"><Icon name="download" :size="17" /> Download report</a>
        </div>

        <StatStrip class="mt-6" :items="stats" />

        <div class="mt-10 grid gap-x-14 gap-y-10 lg:grid-cols-[1.7fr_1fr]">
            <section class="min-w-0">
                <h2 class="section-title">The class this week</h2>
                <p class="mb-4 mt-0.5 text-muted">Choose a window to find that student in the list below.</p>
                <template v-if="total"><ClassBuilding :people="activity.people" pickable @pick="find" /><StateLegend class="mt-3" :counts="activity.counts" /></template>
                <p v-else class="text-muted">No students in this view.</p>
            </section>
            <section class="min-w-0">
                <h2 class="section-title mb-3">Needs your help</h2>
                <StuckList :students="activity.stuck.slice(0, 5).map((s) => ({ ...s, href: route('faculty.course', { course: course.id, search: s.name }) }))" />
                <p v-if="activity.stuck.length > 5" class="mt-2 text-sm text-muted">{{ activity.stuck.length - 5 }} more. Look for the windows with a red frame.</p>
            </section>
        </div>

        <section class="mt-14">
            <h2 class="section-title">Where the class gets stuck</h2>
            <p class="mt-0.5 text-muted">Hardest first. The bar is the whole class: solved, then tried but not solved.</p>
            <ul v-if="tried.length" class="sheet mt-4">
                <li v-for="p in showAll ? tried : tried.slice(0, 6)" :key="p.id" class="ruled grid items-center gap-x-6 gap-y-2 px-3 py-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)_9.5rem]">
                    <Link :href="route('problems.show', p.id)" class="min-w-0 font-medium hover:text-brand">{{ p.name }} <DifficultyBadge class="ml-1.5 !font-normal" :name="LEVEL[p.difficulty_id]" /></Link>
                    <span class="flex h-3 overflow-hidden rounded-[2px] bg-layer3" aria-hidden="true"><i class="h-full bg-ok" :style="{ width: share(p.solved) }"></i><i class="h-full bg-sun" :style="{ width: share(p.tried - p.solved) }"></i></span>
                    <span class="text-sm text-muted sm:text-right"><b class="font-semibold text-fg">{{ p.solved }} of {{ p.tried }}</b> who tried</span>
                </li>
            </ul>
            <p v-else class="mt-4 text-muted">Nobody in this view has tried a problem yet.</p>
            <div class="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-muted">
                <button v-if="tried.length > 6" type="button" class="link" @click="showAll = !showAll">{{ showAll ? 'Show fewer' : `Show all ${tried.length}` }}</button>
                <span v-if="untried.length">{{ count(untried.length, 'problem') }} nobody has tried: {{ untried.slice(0, 3).map((p) => p.name).join(', ') }}{{ untried.length > 3 ? ' and more' : '' }}</span>
            </div>
        </section>

        <div ref="table" class="scroll-mt-20 pt-14">
            <h2 class="section-title mb-4">Students</h2>
            <FilterBar :f="f" :selects="selects" @clear="clear" />
            <StudentTable :students="students" />
        </div>
    </AppLayout>
</template>
