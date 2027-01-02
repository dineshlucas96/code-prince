<script setup>
/**
 * The product, acted out: a first attempt that fails one hidden case, the fix, and the pass.
 * The five cases and both verdicts are what the judge really gives for this code on the demo problem.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Icon from './Icon.vue';
import { calm } from '@/Composables/motion';

const FIRST = ['n = int(input())', 'nums = list(map(int, input().split()))', 'total = 0', 'for x in nums:', '    if x > 0:', '        total += x', 'print(total)'];
const FIXED = [...FIRST.slice(0, 4), '    total += x', 'print(total)'];

const lines = ref(FIXED);
const caret = ref(-1);           // line being typed
const marked = ref([]);          // lines selected for the fix
const cells = ref([1, 1, 1, 1, 1]);      // null waiting, 1 passed, 0 failed
const phase = ref('right');      // typing | judging | wrong | right
const pressed = ref(false);
const done = ref(true);

const verdict = computed(() => ({
    typing: ['Not submitted yet', 'text-muted'], judging: ['Running the test cases', 'text-info'],
    wrong: ['Wrong answer', 'text-danger'], right: ['Accepted', 'text-ok'],
}[phase.value]));
const note = computed(() => ({ wrong: '4 of 5 passed. Failed on hidden test case 3.', right: '5 of 5 test cases passed' }[phase.value] ?? ''));

const paint = (line) => line.split(/(\b(?:for|in|if)\b|\b(?:int|input|list|map|print)\b|\b\d+\b)/).map((t) => ({
    t, c: /^(for|in|if)$/.test(t) ? 'text-brand' : /^(int|input|list|map|print)$/.test(t) ? 'text-hard' : /^\d+$/.test(t) ? 'text-medium' : '',
}));

let run = 0;      // a new run, or leaving the page, cancels the old one
const wait = (ms, id) => new Promise((ok, stop) => setTimeout(() => (id === run ? ok() : stop(new Error('cancelled'))), ms));

async function judge(result, id) {
    pressed.value = true; await wait(180, id); pressed.value = false;
    phase.value = 'judging'; cells.value = Array(5).fill(null);
    for (let i = 0; i < 5; i++) { await wait(260, id); cells.value[i] = result[i]; }
    await wait(300, id);
    phase.value = result.every(Boolean) ? 'right' : 'wrong';
}

async function play() {
    const id = ++run;
    done.value = false; phase.value = 'typing'; cells.value = Array(5).fill(null); lines.value = ['']; marked.value = [];
    try {
        for (let i = 0; i < FIRST.length; i++) {
            caret.value = i; lines.value[i] = '';
            const text = FIRST[i]; const indent = text.length - text.trimStart().length;
            for (let k = indent + 1; k <= text.length; k++) { lines.value[i] = text.slice(0, k); await wait(k % 5 ? 24 : 42, id); }
            await wait(110, id);
        }
        await wait(350, id);
        await judge([1, 1, 0, 1, 1], id);
        await wait(1700, id);
        marked.value = [4]; caret.value = 4; await wait(700, id);
        phase.value = 'typing'; marked.value = [];
        lines.value = [...FIRST.slice(0, 4), FIRST[5], FIRST[6]]; await wait(350, id);
        lines.value = FIXED.slice(); await wait(700, id);
        await judge([1, 1, 1, 1, 1], id);
        caret.value = -1; done.value = true;
    } catch { /* cancelled */ }
}

const root = ref(null);
let io;
onMounted(() => {
    if (calm()) return;
    lines.value = ['']; cells.value = Array(5).fill(null); phase.value = 'typing'; done.value = false;
    io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); play(); } }, { threshold: 0.35 });
    io.observe(root.value);
});
onBeforeUnmount(() => { run++; io?.disconnect(); });
</script>

<template>
    <div ref="root" class="grid overflow-hidden rounded-xl bg-layer1 text-fg border border-line shadow-pop lg:grid-cols-[1fr_1.35fr]">
        <div class="border-b border-line p-5 sm:p-7 lg:border-b-0 lg:border-r">
            <p class="text-2xl font-semibold leading-tight">Sum of Numbers</p>
            <p class="mt-1 text-sm font-medium text-easy">Easy</p>
            <p class="mt-4">You are given an integer <code class="rounded-md bg-layer2 px-1.5 py-0.5 font-mono text-[14px]">n</code> followed by <code class="rounded-md bg-layer2 px-1.5 py-0.5 font-mono text-[14px]">n</code> integers. Print their sum.</p>
            <div class="mt-5 hidden grid-cols-2 gap-3 sm:grid">
                <div><p class="mb-1 text-xs text-muted">Input</p><pre class="io min-h-[4.5rem]">3
1 2 3</pre></div>
                <div><p class="mb-1 text-xs text-muted">Output</p><pre class="io min-h-[4.5rem]">6</pre></div>
            </div>
        </div>
        <div class="flex min-w-0 flex-col">
            <div class="flex min-h-12 items-center justify-between border-b border-line pl-5 pr-3 text-sm text-muted">
                Python 3
                <span aria-hidden="true" class="rounded-lg bg-brand-fill px-4 py-1.5 font-medium text-white transition-transform duration-150" :class="pressed && 'scale-90 brightness-75'">Submit</span>
            </div>
            <div class="h-[15.5rem] overflow-x-auto py-4 font-mono text-[14px] leading-7 sm:text-sm sm:leading-7" aria-hidden="true">
                <div v-for="(l, i) in lines" :key="i" class="whitespace-pre pr-4 transition-colors duration-300" :class="marked.includes(i) && 'bg-danger/20'"><span class="mr-4 inline-block w-9 select-none text-right text-faint">{{ i + 1 }}</span><span v-for="(p, k) in paint(l)" :key="k" :class="p.c">{{ p.t }}</span><i v-if="caret === i" class="caret"></i></div>
            </div>
            <div class="border-t border-line px-5 py-4">
                <div class="flex gap-1.5" aria-hidden="true">
                    <i v-for="(c, i) in cells" :key="i" class="h-3 flex-1 rounded-[2px] transition-colors duration-500"
                        :class="[c === null ? 'bg-layer3' : c ? 'cell-lit bg-ok' : 'cell-lit bg-danger', phase === 'judging' && c === null && 'cell-wait']" :style="{ animationDelay: c === null ? `${i * 90}ms` : '0s' }"></i>
                </div>
                <div class="mt-3 flex min-h-[3.25rem] items-start justify-between gap-3">
                    <p><Transition name="verdict" mode="out-in"><span :key="phase" class="inline-block text-2xl font-semibold leading-tight" :class="verdict[1]">{{ verdict[0] }}</span></Transition>
                        <span class="block min-h-[1.4em] text-sm text-muted">{{ note }}</span></p>
                    <button v-if="done" type="button" class="btn-ghost btn-sm" @click="play"><Icon name="refresh" :size="15" /> Replay</button>
                </div>
            </div>
        </div>
    </div>
</template>

<style scoped>
.caret { display: inline-block; width: 2px; height: 1.15em; margin-left: 1px; vertical-align: text-bottom; background: rgb(var(--brand)); animation: blink 1s steps(2) infinite; }
@keyframes blink { 50% { opacity: 0; } }
.verdict-enter-active { transition: transform 0.35s cubic-bezier(0.3, 1.5, 0.4, 1), opacity 0.2s; }
.verdict-leave-active { transition: opacity 0.1s; }
.verdict-enter-from { opacity: 0; transform: translateY(10px); }
.verdict-leave-to { opacity: 0; }
</style>
