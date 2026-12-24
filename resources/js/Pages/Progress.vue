<script setup>
import { computed } from 'vue';
import { Head, router } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import Heatmap from '@/Components/Heatmap.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import EmptyState from '@/Components/EmptyState.vue';

const props = defineProps({ overall: Object, courses: Array, heatmap: Object, board: Object, courseOptions: Array });

const rows = computed(() => {
    const top = props.board?.top ?? [];
    const me = props.board?.me;
    return me && !top.some((t) => t.id === me.id) ? [...top, { gap: true }, me] : top;
});
const pick = (e) => router.get(route('progress'), { course: e.target.value }, { preserveScroll: true, preserveState: true });
const diff = [['easy', 'Easy', 'text-easy'], ['medium', 'Medium', 'text-medium'], ['hard', 'Hard', 'text-hard']];
</script>

<template>
    <Head title="Dashboard" />
    <AppLayout>
        <h1 class="mb-6 text-2xl font-bold tracking-tight">My dashboard</h1>

        <div class="mb-6 grid gap-4 sm:grid-cols-4">
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Total solved</p><p class="mt-1 text-3xl font-bold tabular-nums">{{ overall.total }}</p></div>
            <div v-for="[k, label, cls] in diff" :key="k" class="card p-4">
                <p class="text-xs uppercase tracking-wide text-faint">{{ label }}</p><p class="mt-1 text-3xl font-bold tabular-nums" :class="cls">{{ overall[k] }}</p>
            </div>
        </div>

        <section class="card mb-6 p-5">
            <h2 class="mb-4 font-semibold">Daily activity</h2>
            <Heatmap :data="heatmap" />
        </section>

        <div class="grid gap-6 lg:grid-cols-2">
            <section>
                <h2 class="mb-3 text-sm font-semibold uppercase tracking-wide text-faint">Course-wise progress</h2>
                <div v-if="courses.length" class="space-y-3">
                    <div v-for="c in courses" :key="c.id" class="card p-4">
                        <div class="flex items-center justify-between">
                            <p class="font-medium"><span class="mr-2 font-mono text-xs text-brand">{{ c.code }}</span>{{ c.name }}</p>
                            <span class="text-xs text-muted">{{ c.solved.total }} / {{ c.totals.total }}</span>
                        </div>
                        <div class="mt-2"><ProgressBar :value="c.solved.total" :max="c.totals.total" /></div>
                        <div class="mt-3 flex gap-5 text-xs">
                            <span v-for="[k, label, cls] in diff" :key="k" class="text-muted"><b :class="cls">{{ c.solved[k] }}</b> / {{ c.totals[k] }} {{ label }}</span>
                        </div>
                    </div>
                </div>
                <div v-else class="card"><EmptyState icon="book" title="No courses yet" text="You will see your courses here once you are enrolled." /></div>
            </section>

            <section v-if="board">
                <div class="mb-3 flex items-center justify-between">
                    <h2 class="text-sm font-semibold uppercase tracking-wide text-faint">Leaderboard</h2>
                    <select class="input !w-auto" :value="board.course.id" @change="pick">
                        <option v-for="c in courseOptions" :key="c.id" :value="c.id">{{ c.code }}</option>
                    </select>
                </div>
                <div class="card overflow-hidden">
                    <div class="border-b border-line px-4 py-3 text-sm">
                        Your rank in <b>{{ board.course.code }}</b>:
                        <b class="text-brand">#{{ board.rank ?? '–' }}</b> <span class="text-muted">out of {{ board.size }} students</span>
                    </div>
                    <table class="w-full">
                        <thead><tr class="border-b border-line"><th class="th w-12">#</th><th class="th">Student</th><th class="th text-center">E</th><th class="th text-center">M</th><th class="th text-center">H</th><th class="th text-center">Total</th></tr></thead>
                        <tbody>
                            <template v-for="(r, i) in rows" :key="i">
                                <tr v-if="r.gap"><td colspan="6" class="px-4 py-1 text-center text-faint">⋯</td></tr>
                                <tr v-else class="table-row" :class="r.id === board.me?.id && 'bg-brand/10'">
                                    <td class="td tabular-nums text-muted">{{ r.rank }}</td>
                                    <td class="td"><span class="font-medium">{{ r.name }}</span><span v-if="r.id === board.me?.id" class="ml-2 text-xs text-brand">you</span>
                                        <p class="text-xs text-faint">{{ [r.dept, r.section].filter(Boolean).join(' · ') }}</p></td>
                                    <td class="td text-center tabular-nums text-easy">{{ r.easy }}</td>
                                    <td class="td text-center tabular-nums text-medium">{{ r.medium }}</td>
                                    <td class="td text-center tabular-nums text-hard">{{ r.hard }}</td>
                                    <td class="td text-center font-semibold tabular-nums">{{ r.total }}</td>
                                </tr>
                            </template>
                        </tbody>
                    </table>
                </div>
            </section>
        </div>
    </AppLayout>
</template>
