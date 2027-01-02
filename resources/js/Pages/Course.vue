<script setup>
import { computed } from 'vue';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import EmptyState from '@/Components/EmptyState.vue';
import Icon from '@/Components/Icon.vue';
import { count } from '@/Composables/activity';

const props = defineProps({ course: Object, topics: Array, untopiced: Array, next: Object });

// A floor for each topic, a window for each problem
const floors = computed(() => [
    ...props.topics.filter((t) => t.problems.length).map((t) => ({ key: t.id, name: t.name, problems: t.problems })),
    ...(props.untopiced.length ? [{ key: 'other', name: 'Other problems', problems: props.untopiced }] : []),
]);
const solved = (list) => list.filter((p) => p.status === 'solved').length;
const all = computed(() => [...new Map(floors.value.flatMap((f) => f.problems).map((p) => [p.id, p])).values()]);
const STATE = { solved: 'Solved', attempted: 'Tried' };
</script>

<template>
    <Head :title="course.code" />
    <AppLayout>
        <Link :href="route('dashboard')" class="back-link"><Icon name="arrow-left" :size="15" /> Courses</Link>
        <div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
            <div>
                <p class="code-tag">{{ course.code }}</p>
                <h1 class="page-title mt-1">{{ course.name }}</h1>
                <p v-if="course.description" class="mt-2 max-w-[60ch] text-muted sm:text-lg">{{ course.description }}</p>
            </div>
            <p v-if="all.length" class="leading-tight"><span class="text-4xl font-semibold tabular-nums">{{ solved(all) }}</span><span class="text-lg text-muted"> of {{ all.length }} windows lit</span></p>
        </div>

        <div v-if="floors.length" class="mt-8">
            <div class="building">
                <section v-for="f in floors" :key="f.key" :aria-label="f.name">
                    <h2 class="sign"><span>{{ f.name }}</span><span class="text-sm font-medium opacity-80">{{ solved(f.problems) }} of {{ f.problems.length }}</span></h2>
                    <div class="floor">
                        <Link v-for="p in f.problems" :key="p.id" :href="route('problems.show', p.id)" class="window" :class="[p.status, next?.id === p.id && 'next']">
                            <span class="text-base font-semibold leading-tight">{{ p.name }}</span>
                            <span class="mt-auto flex items-center justify-between gap-2 text-xs font-medium"><span>{{ p.difficulty?.difficulty }}</span><span v-if="STATE[p.status]" class="flex items-center gap-1"><Icon v-if="p.status === 'solved'" name="check" :size="14" stroke="3" />{{ STATE[p.status] }}</span></span>
                            <span class="text-xs opacity-80">{{ p.solved_by ? `${count(p.solved_by, 'student')} solved it` : 'Be the first to solve it' }}</span>
                        </Link>
                    </div>
                </section>
                <div class="ground">
                    <Link v-if="next" :href="route('problems.show', next.id)" class="door"><span class="text-xs">{{ next.started ? 'Carry on with' : 'Start here' }}</span><span class="text-lg font-semibold leading-tight">{{ next.name }}</span></Link>
                    <p v-else class="door">{{ solved(all) === all.length ? 'Every light is on. Course complete.' : 'More problems are on the way.' }}</p>
                </div>
            </div>
            <div class="kerb"></div>
        </div>
        <div v-else class="sheet mt-10">
            <EmptyState title="No problems yet" text="Nothing has been published for this course so far." />
        </div>
    </AppLayout>
</template>

<style scoped>
.sign { display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; padding: 0.55rem 1.1rem 0.45rem; background: var(--scene-wall-a); border-top: 3px solid var(--scene-lit-edge); color: #161a2e; font-size: 1.15rem; font-weight: 600; }
.floor { display: grid; grid-template-columns: repeat(auto-fit, minmax(10.5rem, 1fr)); gap: 0.9rem; padding: 1.1rem; }
.window { position: relative; display: flex; min-height: 7rem; flex-direction: column; gap: 0.15rem; border: 3px solid var(--scene-lit-edge); border-radius: 3px; padding: 0.7rem 0.8rem; background: #2c4a78; color: #fff; transition: filter 0.15s; }
.window:hover { filter: brightness(1.12); }
.window.attempted { padding-bottom: 1.3rem; background: linear-gradient(#2c4a78 calc(100% - 0.7rem), #ffd91a 0); }
.window.solved { background: #ffd91a; color: #161a2e; }
.window.solved:hover { filter: brightness(0.96); }
.window.next { outline: 3px solid #ffd91a; outline-offset: 2px; }
.ground { display: flex; justify-content: center; background: var(--scene-wall-a); border-top: 3px solid var(--scene-lit-edge); padding: 1.1rem 1.1rem 0; }
.door { display: flex; min-width: min(20rem, 100%); flex-direction: column; align-items: center; border-radius: 6px 6px 0 0; background: #1a42be; color: #fff; padding: 0.9rem 1.6rem 1.1rem; text-align: center; transition: background 0.15s; }
a.door:hover { background: #113094; }
@media (max-width: 639px) { .floor { grid-template-columns: 1fr 1fr; gap: 0.6rem; padding: 0.7rem; } .window { min-height: 7.5rem; padding: 0.55rem 0.6rem; } .window.attempted { padding-bottom: 1.2rem; } }
</style>
