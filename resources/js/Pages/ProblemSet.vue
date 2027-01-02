<script setup>
import { computed, reactive, watch } from 'vue';
import { Head, Link, router } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';
import { count, paneFor } from '@/Composables/activity';

const props = defineProps({ problems: Object, courses: Array, difficulties: Array, filters: Object, counts: Object });

const f = reactive({
    search: props.filters.search ?? '',
    course: props.filters.course ?? '',
    topic: props.filters.topic ?? '',
    difficulty: props.filters.difficulty ?? '',
    status: props.filters.status ?? '',
});

const topics = computed(() => {
    const list = props.courses.filter((c) => !f.course || c.id == f.course).flatMap((c) => c.topics);
    return list;
});

let timer;
function apply() {
    const query = Object.fromEntries(Object.entries(f).filter(([, v]) => v !== '' && v != null));
    router.get(route('problems.index'), query, { preserveState: true, preserveScroll: true, replace: true });
}
watch(() => f.search, () => { clearTimeout(timer); timer = setTimeout(apply, 300); });
watch(() => f.course, () => { f.topic = ''; apply(); });
watch(() => [f.topic, f.difficulty, f.status], apply);

const hasFilters = computed(() => [f.search, f.course, f.topic, f.difficulty].some((v) => v !== ''));
const reset = () => { f.search = f.course = f.topic = f.difficulty = ''; };

const tabs = computed(() => [
    ['', 'All', props.counts.todo + props.counts.tried + props.counts.solved],
    ['todo', 'To do', props.counts.todo], ['tried', 'Tried', props.counts.tried], ['solved', 'Solved', props.counts.solved],
]);
const open = computed(() => props.problems.data.filter((p) => p.status !== 'solved'));
const surprise = () => router.visit(route('problems.show', open.value[Math.floor(Math.random() * open.value.length)].id));
</script>

<template>
    <Head title="Problems" />
    <AppLayout>
        <div class="flex flex-wrap items-center justify-between gap-4">
            <h1 class="page-title">Problems</h1>
            <button v-if="open.length" type="button" class="btn-primary" @click="surprise">Pick one for me</button>
        </div>

        <div class="mt-5 flex gap-1 overflow-x-auto border-b border-line" role="group" aria-label="Show">
            <button v-for="[id, label, n] in tabs" :key="id" type="button" class="tab !px-4 !text-base" :class="f.status === id && 'tab-on'" :aria-pressed="f.status === id" @click="f.status = id">
                {{ label }} <span class="text-sm tabular-nums text-faint">{{ n }}</span></button>
        </div>

        <div class="mb-6 mt-5 grid grid-cols-2 items-center gap-2.5 sm:flex sm:flex-wrap">
            <input v-model="f.search" type="search" placeholder="Search by title" aria-label="Search problems" class="input col-span-2 sm:!w-auto sm:min-w-[14rem] sm:flex-1" />
            <select v-model="f.course" aria-label="Course" class="input col-span-2 sm:!w-auto sm:max-w-64">
                <option value="">All courses</option>
                <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} {{ c.name }}</option>
            </select>
            <select v-model="f.topic" aria-label="Topic" class="input sm:!w-auto sm:max-w-52">
                <option value="">All topics</option>
                <option v-for="t in topics" :key="t.id" :value="t.id">{{ t.name }}</option>
            </select>
            <select v-model="f.difficulty" aria-label="Difficulty" class="input sm:!w-auto">
                <option value="">Any difficulty</option>
                <option v-for="d in difficulties" :key="d.id" :value="d.id">{{ d.difficulty }}</option>
            </select>
            <button v-if="hasFilters" type="button" class="btn-ghost" @click="reset"><Icon name="x" :size="16" /> Clear</button>
        </div>

        <div class="sheet">
            <table v-if="problems.data.length">
                <thead>
                    <tr>
                        <th class="th w-12"><span class="sr-only">Status</span></th>
                        <th class="th">Title</th>
                        <th class="th hidden md:table-cell">Course</th>
                        <th class="th hidden sm:table-cell">Solved by</th>
                        <th class="th w-28">Difficulty</th>
                    </tr>
                </thead>
                <tbody>
                    <tr v-for="p in problems.data" :key="p.id" class="ruled relative hover:bg-layer2/60">
                        <td class="td py-2"><i class="pane" :class="paneFor(p.status)"></i><span class="sr-only">{{ p.status === 'solved' ? 'Solved' : p.status ? 'Tried' : 'Not started' }}</span></td>
                        <td class="td"><Link :href="route('problems.show', p.id)" class="text-base font-semibold after:absolute after:inset-0 hover:text-brand" :class="p.status === 'solved' && '!font-normal text-muted'">{{ p.name }}</Link>
                            <p class="text-sm text-muted">{{ p.topics.map((t) => t.name).join(', ') }}<span v-if="p.status === 'attempted'" class="font-medium text-medium">{{ p.topics.length ? ', ' : '' }}not solved yet</span></p></td>
                        <td class="td hidden md:table-cell"><span class="font-mono text-[13px] text-muted">{{ p.course?.code }}</span></td>
                        <td class="td hidden text-sm text-muted sm:table-cell">{{ p.solved_by ? count(p.solved_by, 'student') : 'Nobody yet' }}</td>
                        <td class="td"><DifficultyBadge :name="p.difficulty?.difficulty" /></td>
                    </tr>
                </tbody>
            </table>
            <EmptyState v-else :title="f.status === 'tried' ? 'Nothing half-finished' : f.status === 'solved' ? 'Nothing solved yet' : f.status === 'todo' ? 'Nothing left to start' : hasFilters ? 'No problems match' : 'No problems yet'"
                :text="hasFilters ? 'Remove a filter or search for something else.' : f.status ? '' : 'Problems appear here once your courses have some.'" />
        </div>
        <Pagination :meta="problems" />
    </AppLayout>
</template>
