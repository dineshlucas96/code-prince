<script setup>
import { computed, reactive, watch } from 'vue';
import { Head, Link, router } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Icon from '@/Components/Icon.vue';
import StatusIcon from '@/Components/StatusIcon.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';

const props = defineProps({ problems: Object, courses: Array, difficulties: Array, filters: Object });

const f = reactive({
    search: props.filters.search ?? '',
    course: props.filters.course ?? '',
    topic: props.filters.topic ?? '',
    difficulty: props.filters.difficulty ?? '',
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
watch(() => [f.topic, f.difficulty], apply);

const hasFilters = computed(() => Object.values(f).some((v) => v !== ''));
const reset = () => { f.search = f.course = f.topic = f.difficulty = ''; };
</script>

<template>
    <Head title="Problems" />
    <AppLayout>
        <h1 class="mb-6 text-2xl font-bold tracking-tight">Problems</h1>

        <div class="mb-4 flex flex-wrap items-center gap-2.5">
            <div class="relative min-w-[14rem] flex-1">
                <Icon name="search" :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
                <input v-model="f.search" type="search" placeholder="Search problems" class="input !pl-9" />
            </div>
            <select v-model="f.course" class="input !w-auto">
                <option value="">All courses</option>
                <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} — {{ c.name }}</option>
            </select>
            <select v-model="f.topic" class="input !w-auto">
                <option value="">All topics</option>
                <option v-for="t in topics" :key="t.id" :value="t.id">{{ t.name }}</option>
            </select>
            <select v-model="f.difficulty" class="input !w-auto">
                <option value="">Any difficulty</option>
                <option v-for="d in difficulties" :key="d.id" :value="d.id">{{ d.difficulty }}</option>
            </select>
            <button v-if="hasFilters" class="btn-ghost btn-sm" @click="reset"><Icon name="x" :size="14" /> Clear</button>
        </div>

        <div class="card overflow-hidden">
            <table class="w-full">
                <thead class="border-b border-line bg-layer2/40">
                    <tr>
                        <th class="th w-14">Status</th>
                        <th class="th">Title</th>
                        <th class="th hidden md:table-cell">Course</th>
                        <th class="th hidden lg:table-cell">Topics</th>
                        <th class="th w-28">Difficulty</th>
                    </tr>
                </thead>
                <tbody>
                    <tr v-for="p in problems.data" :key="p.id" class="table-row">
                        <td class="td"><StatusIcon :status="p.status" /></td>
                        <td class="td">
                            <Link :href="route('problems.show', p.id)" class="font-medium hover:text-brand">{{ p.name }}</Link>
                        </td>
                        <td class="td hidden md:table-cell">
                            <span class="font-mono text-xs text-muted">{{ p.course?.code }}</span>
                        </td>
                        <td class="td hidden lg:table-cell">
                            <div class="flex flex-wrap gap-1.5">
                                <span v-for="t in p.topics" :key="t.id" class="chip">{{ t.name }}</span>
                            </div>
                        </td>
                        <td class="td"><DifficultyBadge :name="p.difficulty?.difficulty" /></td>
                    </tr>
                </tbody>
            </table>
            <EmptyState v-if="!problems.data.length" icon="search" title="No problems found"
                :text="hasFilters ? 'Try changing or clearing the filters.' : 'No problems are available in your courses yet.'" />
            <Pagination :meta="problems" class="border-t border-line" />
        </div>
    </AppLayout>
</template>
