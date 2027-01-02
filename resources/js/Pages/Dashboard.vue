<script setup>
import { computed } from 'vue';
import { Head, Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import CampusBanner from '@/Components/CampusBanner.vue';
import EmptyState from '@/Components/EmptyState.vue';
import { isPending, statusMeta, timeAgo } from '@/Composables/submission';
import { count, greeting, paneFor, thisWeek } from '@/Composables/activity';

const props = defineProps({ courses: Array, recent: Array, days: Object });

const name = usePage().props.auth.user.name.split(' ')[0];

// Today and the six days before it
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const week = computed(() => Array.from({ length: 7 }, (_, i) => {
    const d = new Date(); d.setDate(d.getDate() - 6 + i);
    return { key: iso(d), day: i === 6 ? 'Today' : d.toLocaleString('en', { weekday: 'short' }), ...(props.days[iso(d)] ?? { total: 0, accepted: 0 }) };
}));
const sum = (k) => week.value.reduce((a, d) => a + d[k], 0);
const headline = computed(() => {
    if (!props.courses.length) return 'Your courses will appear here once the college enrols you.';
    const passed = sum('accepted');
    return passed ? `${count(passed, 'solution')} accepted this week.` : sum('total') ? 'You have been at it this week. Keep going.' : 'Nothing submitted this week yet. Pick up where you left off.';
});

// One thing to do now: the last attempt that failed, otherwise the next problem in a course
const last = computed(() => props.recent.find((s) => !s.solved && !isPending(s.status)));
const now = computed(() => {
    if (last.value) return { id: last.value.problem_id, name: last.value.problem?.name, note: `Last attempt ${timeAgo(last.value.created_at)}: ${statusMeta(last.value.status).label.toLowerCase()}`, action: 'Try it again' };
    const c = props.courses.find((x) => x.next?.started) ?? props.courses.find((x) => x.next);
    return c && { id: c.next.id, name: c.next.name, note: `Next in ${c.name}`, action: c.next.started ? 'Carry on' : 'Start' };
});
const thisWeeks = computed(() => props.recent.filter((s) => thisWeek(s.created_at)));
</script>

<template>
    <Head title="Courses" />
    <AppLayout>
        <template #banner><CampusBanner :title="`${greeting()}, ${name}`" :text="headline" /></template>

        <div v-if="now" class="flex flex-wrap items-center justify-between gap-x-6 gap-y-4 rounded-xl bg-sun p-5 text-[#161a2e] sm:px-7 sm:py-6">
            <div><p class="text-2xl font-semibold leading-tight">{{ now.name }}</p><p class="mt-1">{{ now.note }}</p></div>
            <Link :href="route('problems.show', now.id)" class="btn !min-h-12 bg-[#161a2e] !px-6 !text-base text-white hover:bg-black">{{ now.action }}</Link>
        </div>

        <div class="mt-10 grid gap-x-14 gap-y-12 lg:grid-cols-[1.9fr_1fr]">
            <section class="min-w-0">
                <h2 class="section-title">Your courses</h2>
                <p v-if="courses.length" class="mt-0.5 text-muted">Each window is a problem. Solve it to switch on the light.</p>
                <div class="sheet mt-4">
                    <div v-for="c in courses" :key="c.id" class="border-b border-line px-3 py-5">
                        <div class="flex items-start justify-between gap-4">
                            <div><p class="code-tag">{{ c.code }}</p>
                                <h3 class="text-xl font-semibold leading-snug"><Link :href="route('courses.show', c.id)" class="hover:text-brand">{{ c.name }}</Link></h3></div>
                            <p class="whitespace-nowrap pt-5 text-sm text-muted"><span class="text-xl font-semibold text-fg tabular-nums">{{ c.solved }}</span> of {{ c.total }} solved</p>
                        </div>
                        <div v-if="c.problems.length" class="mt-3 flex flex-wrap gap-1.5">
                            <Link v-for="p in c.problems" :key="p.id" :href="route('problems.show', p.id)" class="window-link" :title="p.name"
                                :aria-label="`${p.name}, ${p.status === 'solved' ? 'solved' : p.status ? 'tried' : 'not started'}`"><i class="pane" :class="paneFor(p.status)"></i></Link>
                        </div>
                        <p class="mt-3 text-sm">
                            <Link v-if="c.next" :href="route('problems.show', c.next.id)" class="link">{{ c.next.started ? 'Finish' : 'Next' }}: {{ c.next.name }}</Link>
                            <span v-else-if="c.total && c.solved === c.total" class="font-medium text-ok">Every light is on. Course complete.</span>
                            <span v-else class="text-muted">Nothing new to solve yet.</span>
                        </p>
                    </div>
                    <EmptyState v-if="!courses.length" title="You are not enrolled in a course yet"
                        text="If you expected to see one, ask your faculty." />
                </div>
            </section>

            <section class="min-w-0">
                <h2 class="section-title">This week</h2>
                <p class="mt-0.5 text-muted">{{ count(sum('total'), 'submission') }}, {{ sum('accepted') }} accepted</p>
                <ol class="building mt-4 grid grid-cols-7">
                    <li v-for="d in week" :key="d.key" class="flex flex-col items-center pt-3" :title="`${d.day}: ${count(d.total, 'submission')}, ${d.accepted} accepted`">
                        <i class="pane !h-9 !w-7" :class="d.accepted ? 'pane-lit' : d.total ? 'pane-half' : ''"></i>
                        <span class="day mt-3 w-full py-1 text-center text-xs font-medium">{{ d.day }}</span>
                    </li>
                </ol>
                <div class="kerb"></div>
                <ul v-if="thisWeeks.length" class="mt-4">
                    <li v-for="s in thisWeeks" :key="s.id" class="border-b border-line">
                        <Link :href="route('problems.show', s.problem_id)" class="flex items-baseline justify-between gap-3 py-2 hover:text-brand">
                            <span class="min-w-0 truncate">{{ s.problem?.name }}</span><span class="shrink-0 text-sm" :class="statusMeta(s.status).cls">{{ statusMeta(s.status).label }}</span>
                        </Link>
                    </li>
                </ul>
            </section>
        </div>
    </AppLayout>
</template>

<style scoped>
.window-link { display: inline-flex; padding: 2px; border-radius: 4px; }
.window-link:hover .pane { outline: 2px solid rgb(var(--brand)); outline-offset: 1px; }
.day { background: var(--scene-wall-a); color: #161a2e; }
@media (pointer: coarse) { .window-link { padding: 8px 6px; } }
</style>
