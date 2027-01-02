<script setup>
import { computed } from 'vue';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import CampusBanner from '@/Components/CampusBanner.vue';
import EmptyState from '@/Components/EmptyState.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import { isPending, statusMeta, timeAgo } from '@/Composables/submission';
import { count } from '@/Composables/activity';

const props = defineProps({ courses: Array, recent: Array, days: Object });

const sum = (list, k) => list.reduce((a, x) => a + x[k], 0);
const headline = computed(() => (props.courses.length ? `${sum(props.courses, 'solved')} of ${count(sum(props.courses, 'total'), 'problem')} solved` : ''));

// Today and the six days before it
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const week = computed(() => Array.from({ length: 7 }, (_, i) => {
    const d = new Date(); d.setDate(d.getDate() - 6 + i);
    return { key: iso(d), day: i === 6 ? 'Today' : d.toLocaleString('en', { weekday: 'short' }), ...(props.days[iso(d)] ?? { total: 0, accepted: 0 }) };
}));
const most = computed(() => Math.max(4, ...week.value.map((d) => d.total)));

// One thing to do now: the last attempt that failed, otherwise the next problem in a course
const now = computed(() => {
    const last = props.recent.find((s) => !s.solved && !isPending(s.status));
    if (last) return { id: last.problem_id, name: last.problem?.name, note: `${statusMeta(last.status).label}, ${timeAgo(last.created_at)}`, action: 'Try again' };
    const c = props.courses.find((x) => x.next?.started) ?? props.courses.find((x) => x.next);
    return c && { id: c.next.id, name: c.next.name, note: c.name, action: c.next.started ? 'Continue' : 'Start' };
});
</script>

<template>
    <Head title="Courses" />
    <AppLayout>
        <template #banner><CampusBanner title="My courses" :text="headline" /></template>

        <div class="grid gap-x-14 gap-y-12 lg:grid-cols-[1.9fr_1fr]">
            <section class="min-w-0">
                <h2 class="sr-only">Courses</h2>
                <ul class="sheet">
                    <li v-for="c in courses" :key="c.id" class="ruled px-3 py-5">
                        <div class="flex items-start justify-between gap-6">
                            <div class="min-w-0"><p class="code-tag">{{ c.code }}</p>
                                <h3 class="text-xl font-semibold leading-snug"><Link :href="route('courses.show', c.id)" class="hover:text-brand">{{ c.name }}</Link></h3></div>
                            <p class="whitespace-nowrap pt-5 text-sm text-muted"><span class="text-xl font-semibold text-fg tabular-nums">{{ c.solved }}</span> of {{ c.total }}</p>
                        </div>
                        <ProgressBar class="mt-3" :value="c.solved" :max="c.total" />
                        <p class="mt-3 text-sm text-muted">
                            <template v-if="c.next">{{ c.next.started ? 'Unfinished' : 'Next' }}: <Link :href="route('problems.show', c.next.id)" class="link">{{ c.next.name }}</Link></template>
                            <template v-else>{{ c.total && c.solved === c.total ? 'All problems solved' : 'No new problems' }}</template>
                        </p>
                    </li>
                    <li v-if="!courses.length"><EmptyState title="You are not enrolled in a course yet" text="If you expected to see one, ask your faculty." /></li>
                </ul>
            </section>

            <div class="contents lg:block lg:min-w-0 lg:space-y-10">
                <section v-if="now" class="order-first rounded-lg bg-sun p-5 text-[#161a2e]">
                    <h2 class="text-xl font-semibold leading-tight">{{ now.name }}</h2>
                    <p class="mt-1 text-sm">{{ now.note }}</p>
                    <Link :href="route('problems.show', now.id)" class="btn mt-4 w-full bg-[#161a2e] text-white hover:bg-black">{{ now.action }}</Link>
                </section>

                <section>
                    <h2 class="section-title">Last 7 days</h2>
                    <p class="text-sm text-muted">{{ count(sum(week, 'total'), 'submission') }}, {{ sum(week, 'accepted') }} accepted</p>
                    <ol class="mt-4 grid grid-cols-7 gap-2">
                        <li v-for="d in week" :key="d.key" class="text-center" :title="`${count(d.total, 'submission')}, ${d.accepted} accepted`">
                            <span class="flex h-20 flex-col justify-end border-b border-rule">
                                <i class="block bg-layer3" :style="{ height: `${((d.total - d.accepted) / most) * 100}%` }"></i>
                                <i class="block bg-ok" :style="{ height: `${(d.accepted / most) * 100}%` }"></i>
                            </span>
                            <span class="mt-1 block text-xs text-muted">{{ d.day }}</span>
                        </li>
                    </ol>
                </section>
            </div>
        </div>
    </AppLayout>
</template>
