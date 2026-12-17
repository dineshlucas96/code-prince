<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import axios from 'axios';
import { Head, Link } from '@inertiajs/vue3';
import { route } from 'ziggy-js';
import AppLayout from '@/Layouts/AppLayout.vue';
import SplitPane from '@/Components/SplitPane.vue';
import Icon from '@/Components/Icon.vue';
import Modal from '@/Components/Modal.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import CodeEditor from '@/Components/Editor/CodeEditor.vue';
import ResultPanel from '@/Components/Editor/ResultPanel.vue';
import { isPending, statusMeta, timeAgo, LANGUAGES } from '@/Composables/submission';

const props = defineProps({
    problem: Object,
    scaffolds: Object,       // { [languageId]: starter code }
    languages: Array,        // [{ id, key, name, ace }]
    status: String,
});

/* ---------------- language & code (persisted per problem) ---------------- */
const storedLang = Number(localStorage.getItem('lang'));
const languageId = ref(props.languages.some((l) => l.id === storedLang) ? storedLang : props.languages[0].id);
const language = computed(() => props.languages.find((l) => l.id === languageId.value));
const codeKey = (lang) => `code:${props.problem.id}:${lang}`;
const starter = (lang) => props.scaffolds?.[lang] ?? '';
const code = ref(localStorage.getItem(codeKey(languageId.value)) ?? starter(languageId.value));

watch(languageId, (lang, old) => {
    localStorage.setItem(codeKey(old), code.value);
    localStorage.setItem('lang', String(lang));
    code.value = localStorage.getItem(codeKey(lang)) ?? starter(lang);
});
let saveTimer;
watch(code, (c) => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => localStorage.setItem(codeKey(languageId.value), c), 400);
});
function resetCode() {
    if (!confirm('Reset to the starter code? Your current code will be lost.')) return;
    code.value = starter(languageId.value);
}

/* ---------------- editor font size ---------------- */
const fontSize = ref(Number(localStorage.getItem('fontSize')) || 14);
const bump = (d) => { fontSize.value = Math.min(22, Math.max(11, fontSize.value + d)); localStorage.setItem('fontSize', fontSize.value); };

/* ---------------- left panel ---------------- */
const tab = ref('description');
const tabs = computed(() => [
    { id: 'description', label: 'Description', icon: 'file-text' },
    ...(props.problem.hints?.length ? [{ id: 'hints', label: 'Hints', icon: 'lightbulb' }] : []),
    { id: 'submissions', label: 'Submissions', icon: 'history' },
]);
const openHints = reactive({});

/* ---------------- test cases / console ---------------- */
const cases = ref(
    props.problem.testcases.length
        ? props.problem.testcases.map((t) => ({ input: t.testcase, expected: t.expected_output }))
        : [{ input: '', expected: null }],
);
const activeCase = ref(0);
const consoleTab = ref('testcase');
const addCase = () => { if (cases.value.length < 5) { cases.value.push({ input: '', expected: null, custom: true }); activeCase.value = cases.value.length - 1; } };
const removeCase = (i) => { cases.value.splice(i, 1); activeCase.value = Math.max(0, Math.min(activeCase.value, cases.value.length - 1)); };

const runResult = ref(null);
const current = ref(null);        // latest submission shown in the console
const resultKind = ref(null);     // 'run' | 'submit'
const running = ref(false);
const submitting = ref(false);
const busy = computed(() => running.value || submitting.value || (current.value && isPending(current.value.status) && resultKind.value === 'submit'));

function errMessage(e) {
    const r = e.response;
    if (r?.status === 429) return 'You are submitting too fast. Please wait a moment and try again.';
    if (r?.status === 422) return Object.values(r.data.errors ?? {}).flat()[0] ?? 'Invalid request.';
    if (r?.status === 503) return r.data?.message ?? 'The judge is temporarily unavailable. Please try again shortly.';
    return r?.data?.message ?? 'Something went wrong. Please try again.';
}

async function run() {
    if (busy.value) return;
    running.value = true; consoleTab.value = 'result'; resultKind.value = 'run'; runResult.value = null;
    try {
        const { data: started } = await axios.post(route('problems.run', props.problem.id), {
            language_id: languageId.value, code: code.value, inputs: cases.value.map((c) => c.input),
        });
        const data = await waitForRun(started.id);
        // attach the expected output for unedited sample cases
        data.results = data.results.map((r, i) => ({ ...r, input: cases.value[i]?.input, expected: cases.value[i]?.expected ?? null,
            passed: cases.value[i]?.expected != null ? r.passed : null }));
        runResult.value = data;
    } catch (e) {
        runResult.value = { error: e.runMessage ?? errMessage(e), title: 'Could not run' };
    } finally { running.value = false; }
}

/** Runs are queued on the server; poll until the judge has finished (or gave up). */
async function waitForRun(id) {
    const until = Date.now() + 130_000;
    for (let i = 0; Date.now() < until; i++) {
        // Quick first checks, then back off: a whole lab polling every 0.6 s is a lot of requests.
        await new Promise((r) => setTimeout(r, i < 5 ? 600 : 1500));
        let state;
        try { state = (await axios.get(route('problems.run.status', [props.problem.id, id]))).data; } catch { continue; }   // transient
        if (state.status === 'done') return state;
        if (state.status === 'error') throw Object.assign(new Error('run failed'), { runMessage: state.message });
    }
    throw Object.assign(new Error('timeout'), { runMessage: 'The judge is very busy. Please try again in a moment.' });
}

let pollTimer; let polls = 0;
async function submit() {
    if (busy.value) return;
    submitting.value = true; consoleTab.value = 'result'; resultKind.value = 'submit';
    current.value = { status: 'queued', passed_count: 0, total_count: 0 };
    try {
        const { data } = await axios.post(route('problems.submit', props.problem.id), { language_id: languageId.value, code: code.value });
        current.value = data;
        poll(data.id);
    } catch (e) {
        current.value = { status: 'error', error: errMessage(e), passed_count: 0, total_count: 0 };
    } finally { submitting.value = false; }
}
function poll(id) {
    clearTimeout(pollTimer); polls = 0;
    const tick = async () => {
        try {
            const { data } = await axios.get(route('submissions.show', id));
            current.value = data;
            if (!isPending(data.status)) { history.value = null; if (data.status === 'right') localStatus.value = 'solved'; else if (!localStatus.value) localStatus.value = 'attempted'; if (tab.value === 'submissions') loadHistory(); return; }
        } catch { /* transient; keep polling */ }
        if (++polls < 120) pollTimer = setTimeout(tick, polls < 10 ? 700 : 1500);
        else current.value = { ...current.value, status: 'error', error: 'Timed out waiting for the judge. Check the Submissions tab in a moment.' };
    };
    pollTimer = setTimeout(tick, 600);
}
const localStatus = ref(props.status);

/* ---------------- submissions history ---------------- */
const history = ref(null);
const loadingHistory = ref(false);
async function loadHistory() {
    loadingHistory.value = true;
    try { history.value = (await axios.get(route('problems.submissions', props.problem.id))).data; }
    catch { history.value = []; }
    finally { loadingHistory.value = false; }
}
watch(tab, (t) => { if (t === 'submissions' && history.value === null) loadHistory(); });
const detail = ref(null);
const openDetail = async (s) => { detail.value = s; try { detail.value = (await axios.get(route('submissions.show', s.id))).data; } catch {} };
function loadCode(s) {
    languageId.value = s.language_id;
    setTimeout(() => { code.value = s.code; detail.value = null; }, 0);
}

/* ---------------- layout ---------------- */
const wide = ref(window.matchMedia('(min-width: 1024px)').matches);
const mq = window.matchMedia('(min-width: 1024px)');
const onMq = (e) => (wide.value = e.matches);
onMounted(() => mq.addEventListener('change', onMq));
onBeforeUnmount(() => { mq.removeEventListener('change', onMq); clearTimeout(pollTimer); clearTimeout(saveTimer); });
</script>

<template>
    <Head :title="problem.name" />
    <AppLayout full>
        <div class="h-full overflow-auto bg-app p-2">
          <div :class="wide ? 'h-full' : 'flex min-h-[1200px] flex-col'">
            <SplitPane :direction="wide ? 'horizontal' : 'vertical'" :initial="wide ? 44 : 50" :min="25" :max="75" storage-key="editor-main">
                <!-- ===================== LEFT: problem ===================== -->
                <template #first>
                    <section class="card mr-0.5 flex h-full flex-col overflow-hidden !rounded-lg">
                        <div class="flex shrink-0 items-center gap-1 border-b border-line bg-layer2/40 px-2">
                            <button v-for="t in tabs" :key="t.id" @click="tab = t.id"
                                class="relative flex items-center gap-1.5 px-3 py-2.5 text-xs font-medium transition"
                                :class="tab === t.id ? 'text-fg' : 'text-muted hover:text-fg'">
                                <Icon :name="t.icon" :size="14" :class="tab === t.id && 'text-brand'" /> {{ t.label }}
                                <span v-if="tab === t.id" class="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-brand"></span>
                            </button>
                        </div>

                        <div class="min-h-0 flex-1 overflow-y-auto p-5">
                            <!-- Description -->
                            <template v-if="tab === 'description'">
                                <div class="flex items-start justify-between gap-3">
                                    <h1 class="text-xl font-semibold leading-snug">{{ problem.name }}</h1>
                                    <span v-if="localStatus === 'solved'" class="flex shrink-0 items-center gap-1 rounded-full bg-ok/10 px-2.5 py-1 text-xs font-medium text-ok">
                                        <Icon name="check" :size="13" stroke="2.5" /> Solved
                                    </span>
                                </div>
                                <div class="mt-3 flex flex-wrap items-center gap-2">
                                    <DifficultyBadge :name="problem.difficulty?.difficulty" pill />
                                    <Link v-if="problem.course" :href="route('courses.show', problem.course.id)" class="chip font-mono hover:text-fg">{{ problem.course.code }}</Link>
                                    <span v-for="t in problem.topics" :key="t.id" class="chip">{{ t.name }}</span>
                                </div>

                                <div class="prose-problem mt-5" v-html="problem.description"></div>

                                <div v-for="(ex, i) in problem.examples" :key="ex.id ?? i" class="mt-5">
                                    <p class="mb-2 font-semibold">Example {{ i + 1 }}</p>
                                    <div class="space-y-2 rounded-lg border-l-2 border-line bg-layer2/60 p-3 font-mono text-[13px] leading-6">
                                        <div><span class="text-faint">Input:</span><pre class="whitespace-pre-wrap">{{ ex.input }}</pre></div>
                                        <div><span class="text-faint">Output:</span><pre class="whitespace-pre-wrap">{{ ex.output }}</pre></div>
                                        <div v-if="ex.explaination" class="font-sans"><span class="font-mono text-faint">Explanation:</span> {{ ex.explaination }}</div>
                                    </div>
                                </div>

                                <div v-if="problem.constraints?.length" class="mt-6">
                                    <p class="mb-2 font-semibold">Constraints</p>
                                    <ul class="space-y-1.5">
                                        <li v-for="(c, i) in problem.constraints" :key="c.id ?? i"
                                            class="w-fit rounded-md bg-layer2 px-2 py-1 font-mono text-[13px]">{{ c.constraint }}</li>
                                    </ul>
                                </div>
                            </template>

                            <!-- Hints -->
                            <template v-else-if="tab === 'hints'">
                                <p class="mb-4 text-muted">Try the problem on your own first — open a hint only when you are stuck.</p>
                                <div class="space-y-2">
                                    <div v-for="(h, i) in problem.hints" :key="h.id ?? i" class="overflow-hidden rounded-lg border border-line">
                                        <button class="flex w-full items-center justify-between px-4 py-3 text-left font-medium transition hover:bg-layer2/60" @click="openHints[i] = !openHints[i]">
                                            <span class="flex items-center gap-2"><Icon name="lightbulb" :size="16" class="text-medium" /> Hint {{ i + 1 }}</span>
                                            <Icon name="chevron-down" :size="16" class="text-faint transition" :class="openHints[i] && 'rotate-180'" />
                                        </button>
                                        <p v-if="openHints[i]" class="border-t border-line bg-layer2/40 px-4 py-3 text-muted">{{ h.brief }}</p>
                                    </div>
                                </div>
                            </template>

                            <!-- Submissions -->
                            <template v-else>
                                <div v-if="loadingHistory && !history" class="flex justify-center py-10 text-faint"><Icon name="loader" class="animate-spin" /></div>
                                <div v-else-if="history && !history.length" class="py-12 text-center text-muted">
                                    <Icon name="history" :size="28" class="mx-auto mb-2 text-faint" />
                                    You have not submitted a solution to this problem yet.
                                </div>
                                <table v-else-if="history" class="w-full text-sm">
                                    <thead><tr class="text-left text-xs text-faint"><th class="pb-2 font-medium">Status</th><th class="pb-2 font-medium">Language</th><th class="pb-2 font-medium">Runtime</th><th class="pb-2 text-right font-medium">Submitted</th></tr></thead>
                                    <tbody>
                                        <tr v-for="s in history" :key="s.id" class="cursor-pointer border-t border-line transition hover:bg-layer2/60" @click="openDetail(s)">
                                            <td class="py-2.5 font-medium" :class="statusMeta(s.status).cls">{{ statusMeta(s.status).label }}</td>
                                            <td class="py-2.5 text-muted">{{ LANGUAGES[s.language_id] }}</td>
                                            <td class="py-2.5 text-muted">{{ s.runtime_ms != null ? s.runtime_ms + ' ms' : '—' }}</td>
                                            <td class="py-2.5 text-right text-faint">{{ timeAgo(s.created_at) }}</td>
                                        </tr>
                                    </tbody>
                                </table>
                            </template>
                        </div>
                    </section>
                </template>

                <!-- ===================== RIGHT: editor + console ===================== -->
                <template #second>
                    <div class="ml-0.5 h-full">
                        <SplitPane direction="vertical" :initial="62" :min="25" :max="85" storage-key="editor-right">
                            <template #first>
                                <section class="card mb-0.5 flex h-full flex-col overflow-hidden !rounded-lg">
                                    <div class="flex shrink-0 items-center justify-between gap-2 border-b border-line bg-layer2/40 px-3 py-1.5">
                                        <div class="flex items-center gap-2">
                                            <Icon name="code" :size="15" class="text-ok" />
                                            <select v-model="languageId" class="cursor-pointer rounded-md border-0 bg-transparent py-1 pl-1 pr-7 text-xs font-medium text-fg focus:ring-0">
                                                <option v-for="l in languages" :key="l.id" :value="l.id" class="bg-layer1">{{ l.name }}</option>
                                            </select>
                                        </div>
                                        <div class="flex items-center gap-0.5 text-muted">
                                            <button class="btn-ghost !px-2 !py-1 text-xs" title="Smaller font" @click="bump(-1)">A−</button>
                                            <button class="btn-ghost !px-2 !py-1 text-xs" title="Larger font" @click="bump(1)">A+</button>
                                            <button class="btn-ghost !p-1.5" title="Reset to starter code" @click="resetCode"><Icon name="refresh" :size="15" /></button>
                                        </div>
                                    </div>
                                    <div class="min-h-0 flex-1">
                                        <CodeEditor v-model="code" :mode="language.ace" :font-size="fontSize" @run="run" @submit="submit" />
                                    </div>
                                </section>
                            </template>

                            <template #second>
                                <section class="card mt-0.5 flex h-full flex-col overflow-hidden !rounded-lg">
                                    <div class="flex shrink-0 items-center justify-between border-b border-line bg-layer2/40 px-2">
                                        <div class="flex items-center gap-1">
                                            <button v-for="[id, label, icon] in [['testcase', 'Testcase', 'flask'], ['result', 'Result', 'terminal']]" :key="id"
                                                class="relative flex items-center gap-1.5 px-3 py-2.5 text-xs font-medium transition"
                                                :class="consoleTab === id ? 'text-fg' : 'text-muted hover:text-fg'" @click="consoleTab = id">
                                                <Icon :name="icon" :size="14" :class="consoleTab === id && 'text-ok'" /> {{ label }}
                                                <span v-if="consoleTab === id" class="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-brand"></span>
                                            </button>
                                        </div>
                                        <div class="flex items-center gap-2 py-1.5">
                                            <button class="btn-secondary btn-sm" :disabled="busy" title="Run on the sample test cases (Ctrl + ')" @click="run">
                                                <Icon :name="running ? 'loader' : 'play'" :size="13" :class="running && 'animate-spin'" /> Run
                                            </button>
                                            <button class="btn-success btn-sm" :disabled="busy" title="Submit against all test cases (Ctrl + Enter)" @click="submit">
                                                <Icon :name="submitting ? 'loader' : 'upload'" :size="13" :class="submitting && 'animate-spin'" /> Submit
                                            </button>
                                        </div>
                                    </div>

                                    <div class="min-h-0 flex-1 overflow-y-auto p-4">
                                        <!-- testcase editor -->
                                        <template v-if="consoleTab === 'testcase'">
                                            <div class="mb-3 flex flex-wrap items-center gap-2">
                                                <div v-for="(c, i) in cases" :key="i" class="group relative">
                                                    <button class="rounded-lg px-3 py-1.5 text-xs font-medium transition"
                                                        :class="activeCase === i ? 'bg-layer3 text-fg' : 'bg-layer2 text-muted hover:text-fg'" @click="activeCase = i">
                                                        Case {{ i + 1 }}
                                                    </button>
                                                    <button v-if="cases.length > 1" class="absolute -right-1 -top-1 hidden h-4 w-4 items-center justify-center rounded-full bg-layer3 text-faint hover:text-danger group-hover:flex" @click="removeCase(i)">
                                                        <Icon name="x" :size="10" />
                                                    </button>
                                                </div>
                                                <button v-if="cases.length < 5" class="rounded-lg bg-layer2 p-1.5 text-muted transition hover:text-fg" title="Add custom test case" @click="addCase"><Icon name="plus" :size="14" /></button>
                                            </div>
                                            <label class="mb-1 block text-xs text-faint">Input (stdin)</label>
                                            <textarea v-model="cases[activeCase].input" rows="4" spellcheck="false"
                                                class="w-full resize-y rounded-lg border-0 bg-layer2 px-3 py-2 font-mono text-[13px] focus:ring-1 focus:ring-brand"></textarea>
                                            <template v-if="cases[activeCase].expected != null">
                                                <label class="mb-1 mt-3 block text-xs text-faint">Expected output</label>
                                                <pre class="whitespace-pre-wrap rounded-lg bg-layer2 px-3 py-2 font-mono text-[13px]">{{ cases[activeCase].expected }}</pre>
                                            </template>
                                        </template>

                                        <!-- results -->
                                        <template v-else>
                                            <p v-if="!resultKind" class="py-8 text-center text-muted">Run your code or submit it to see the result here.</p>
                                            <div v-else-if="resultKind === 'run' && running" class="flex items-center gap-3 py-6 text-info">
                                                <Icon name="loader" :size="20" class="animate-spin" /> Running on sample test cases…
                                            </div>
                                            <ResultPanel v-else :kind="resultKind" :run="runResult" :submission="current" />
                                        </template>
                                    </div>
                                </section>
                            </template>
                        </SplitPane>
                    </div>
                </template>
            </SplitPane>
          </div>
        </div>

        <!-- submission detail -->
        <Modal :show="!!detail" max-width="2xl" @close="detail = null">
            <div v-if="detail" class="p-6">
                <div class="flex items-start justify-between gap-4">
                    <div>
                        <p class="text-lg font-semibold" :class="statusMeta(detail.status).cls">{{ statusMeta(detail.status).label }}</p>
                        <p class="mt-0.5 text-xs text-muted">{{ LANGUAGES[detail.language_id] }} · {{ timeAgo(detail.created_at) }}
                            <template v-if="detail.total_count"> · {{ detail.passed_count }} / {{ detail.total_count }} passed</template>
                            <template v-if="detail.runtime_ms != null"> · {{ detail.runtime_ms }} ms</template>
                        </p>
                    </div>
                    <button class="btn-ghost !p-1.5" @click="detail = null"><Icon name="x" /></button>
                </div>
                <div class="mt-4"><ResultPanel kind="submit" :submission="detail" /></div>
                <p class="mb-1 mt-5 text-xs text-faint">Code</p>
                <pre class="max-h-72 overflow-auto rounded-lg bg-layer2 p-3 font-mono text-[13px] leading-6">{{ detail.code }}</pre>
                <div class="mt-4 flex justify-end"><button class="btn-secondary btn-sm" @click="loadCode(detail)">Load into editor</button></div>
            </div>
        </Modal>
    </AppLayout>
</template>
