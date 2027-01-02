<script setup>
import { computed } from 'vue';
import { Head, Link, usePage } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import CampusBanner from '@/Components/CampusBanner.vue';
import ClassBuilding from '@/Components/ClassBuilding.vue';
import EmptyState from '@/Components/EmptyState.vue';
import StateLegend from '@/Components/StateLegend.vue';
import StuckList from '@/Components/StuckList.vue';
import { count, greeting, thisWeek } from '@/Composables/activity';

const props = defineProps({ courses: Array });
const name = usePage().props.auth.user.name;

// Somebody in two of your courses is still one student
const everyone = computed(() => new Map(props.courses.flatMap((c) => c.people).map((p) => [p.id, null])));
const worked = computed(() => new Set(props.courses.flatMap((c) => c.people).filter((p) => thisWeek(p.last)).map((p) => p.id)));
const stuck = computed(() => props.courses
    .flatMap((c) => c.stuck.map((s) => ({ ...s, course: c.code, href: route('faculty.course', { course: c.id, search: s.name }) })))
    .sort((a, b) => b.fails - a.fails));
const notStarted = computed(() => props.courses.map((c) => ({ ...c, names: c.people.filter((p) => p.state === 'new').map((p) => p.name) })).filter((c) => c.names.length));
const list = (names) => (names.length > 4 ? `${names.slice(0, 4).join(', ')} and ${names.length - 4} more` : names.join(', '));
</script>

<template>
    <Head title="My courses" />
    <AppLayout>
        <template #banner>
            <CampusBanner :title="`${greeting()}, ${name}`"
                :text="everyone.size ? `${worked.size} of your ${count(everyone.size, 'student')} worked on a problem this week.` : 'Your classes will appear here.'" />
        </template>

        <div v-if="courses.length" class="grid gap-x-14 gap-y-12 lg:grid-cols-[1.7fr_1fr]">
            <section class="min-w-0">
                <h2 class="section-title">Your classes</h2>
                <p class="mt-0.5 text-muted">Every window is a student. It is lit when they worked this week.</p>
                <div class="mt-6 space-y-10">
                    <Link v-for="c in courses" :key="c.id" :href="route('faculty.course', c.id)" class="group block">
                        <div class="mb-3 flex items-end justify-between gap-4">
                            <div><p class="code-tag">{{ c.code }}<span v-if="c.classes.length" class="ml-2 font-sans text-sm font-normal text-muted">{{ c.classes.join('; ') }}</span></p>
                                <h3 class="text-2xl font-semibold leading-tight group-hover:text-brand">{{ c.name }}</h3></div>
                            <p class="shrink-0 text-right leading-tight"><span class="text-3xl font-semibold tabular-nums">{{ c.worked }}</span><span class="text-muted"> of {{ c.students }}</span><br><span class="text-sm text-muted">worked this week</span></p>
                        </div>
                        <ClassBuilding v-if="c.people.length" :people="c.people" />
                        <p v-else class="border-t border-line py-4 text-muted">No students in this class yet.</p>
                        <StateLegend v-if="c.people.length" class="mt-3" :counts="c.counts" />
                    </Link>
                </div>
            </section>

            <div class="min-w-0 space-y-10">
                <section>
                    <h2 class="section-title mb-3">Needs your help</h2>
                    <StuckList :students="stuck.slice(0, 6)" />
                    <p v-if="stuck.length > 6" class="mt-2 text-sm text-muted">{{ stuck.length - 6 }} more in your classes</p>
                </section>
                <section v-if="notStarted.length">
                    <h2 class="section-title mb-3">Not started yet</h2>
                    <ul class="sheet"><li v-for="c in notStarted" :key="c.id" class="ruled px-3 py-3"><p class="code-tag">{{ c.code }}</p><p class="text-muted">{{ list(c.names) }}</p></li></ul>
                </section>
            </div>
        </div>
        <EmptyState v-else title="No courses are assigned to you yet" text="Ask the administrator to add your courses to your faculty record." />
    </AppLayout>
</template>
