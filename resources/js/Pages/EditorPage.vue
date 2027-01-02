<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import axios from 'axios';
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AppLayout from '@/Layouts/AppLayout.vue';
import { ask } from '@/Composables/useConfirm';
import SplitPane from '@/Components/SplitPane.vue';
import Icon from '@/Components/Icon.vue';
import Modal from '@/Components/Modal.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import CodeEditor from '@/Components/Editor/CodeEditor.vue';
import CodePrince from '@/Components/Editor/CodePrince.vue';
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
async function resetCode() {
    if (!(await ask({ title: 'Go back to the starter code?', text: `Your current ${language.value.name} code for this problem will be lost.`, action: 'Reset code', danger: true }))) return;
    code.value = starter(languageId.value);
}

/* ---------------- editor font size ---------------- */
const fontSize = ref(Number(localStorage.getItem('fontSize')) || 14);
const bump = (d) => { fontSize.value = Math.min(22, Math.max(11, fontSize.value + d)); localStorage.setItem('fontSize', fontSize.value); };

/* ---------------- left panel ---------------- */
const tab = ref('description');
const tabs = computed(() => [
    { id: 'description', label: wide.value ? 'Problem' : 'Statement' },
    ...(props.problem.hints?.length ? [{ id: 'hints', label: 'Hints' }] : []),
    { id: 'submissions', label: 'Submissions' },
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
    prince.value?.hide(); running.value = true; consoleTab.value = 'result'; view.value = 'console'; resultKind.value = 'run'; runResult.value = null;
    try {
        const { data: started } = await axios.post(route('problems.run', props.problem.id), {
            language_id: languageId.value, code: code.value, inputs: cases.value.map((c) => c.input),
        });
        const data = await waitForRun(started.id);
        // attach the expected output for unedited sample cases
        data.results = data.results.map((r, i) => ({ ...r, input: cases.value[i]?.input, expected: cases.value[i]?.expected ?? null,
            passed: cases.value[i]?.expected != null ? r.passed : null }));
        runResult.value = data;
        reactToRun(data.error ? [{ error: data.error }] : data.results);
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
    prince.value?.hide(); submitting.value = true; consoleTab.value = 'result'; view.value = 'console'; resultKind.value = 'submit';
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
            if (!isPending(data.status)) { reactToSubmission(data); history.value = null; if (data.status === 'right') localStatus.value = 'solved'; else if (!localStatus.value) localStatus.value = 'attempted'; if (tab.value === 'submissions') loadHistory(); return; }
        } catch { /* transient; keep polling */ }
        if (++polls < 120) pollTimer = setTimeout(tick, polls < 10 ? 700 : 1500);
        else current.value = { ...current.value, status: 'error', error: 'Timed out waiting for the judge. Check the Submissions tab in a moment.' };
    };
    pollTimer = setTimeout(tick, 600);
}
const localStatus = ref(props.status);

/* ---------------- the mascot reacts to what the student's code did (never to a judge outage) ---------------- */
const prince = ref(null);
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
function reactToSubmission(d) {
    if (d.runtime_ms == null || d.error === 'Internal Error') return;      // the judge failed, not the student
    if (d.status === 'right') return prince.value?.show('happy', `All ${plural(d.total_count, 'test case')} passed!`);
    const words = {
        tle: 'It ran out of time. Look for a faster way.',
        mle: 'That used too much memory.',
        error: 'It stopped with an error. Check the message.',
    }[d.status] ?? (d.passed_count ? `${d.passed_count} of ${d.total_count} passed. Have another look.` : 'Not this time. Have another look.');
    prince.value?.show('sad', words);
}
function reactToRun(results) {
    const failed = results.filter((r) => r.error || r.passed === false).length;
    if (failed) prince.value?.show('sad', results.some((r) => r.error) ? 'It stopped with an error. Check the message.' : `${plural(failed, 'sample case')} failed. Have another look.`);
    else if (results.length && results.every((r) => r.passed)) prince.value?.show('happy', 'The samples pass! Now submit it.');
}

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
    setTimeout(() => { code.value = s.code; detail.value = null; view.value = 'code'; }, 0);
}

/* ---------------- layout ---------------- */
// Phones show one of three views at a time, with Run and Submit fixed at the bottom.
const mq = window.matchMedia('(min-width: 768px) and (min-height: 500px)');      // a phone on its side is still a phone
const wide = ref(mq.matches);
const view = ref('problem');      // 'problem' | 'code' | 'console'
const views = [['problem', 'Problem'], ['code', 'Code'], ['console', 'Tests']];
const editorEl = ref(null);
const SYMBOLS = ['(', ')', '[', ']', '{', '}', ':', ';', '"', "'", '=', '+', '-', '*', '/', '%', '<', '>', '!', '&', '|', '_', '#', ','];
const onMq = (e) => (wide.value = e.matches);
onMounted(() => mq.addEventListener('change', onMq));
onBeforeUnmount(() => { mq.removeEventListener('change', onMq); clearTimeout(pollTimer); clearTimeout(saveTimer); });
</script>

<template>
    <Head :title="problem.name" />
    <AppLayout full>
        <div class="flex h-full flex-col bg-layer1">
          <div v-if="!wide" class="grid shrink-0 grid-cols-3 border-b border-line bg-layer2 p-1.5" role="group" aria-label="View">
            <button v-for="[id, label] in views" :key="id" type="button" class="min-h-11 rounded-lg text-sm font-medium"
                :class="view === id ? 'bg-layer1 text-fg shadow-sm' : 'text-muted'" :aria-pressed="view === id" @click="view = id">{{ label }}</button>
          </div>
          <div class="min-h-0 flex-1">
            <SplitPane :initial="42" :min="25" :max="75" storage-key="editor-main" :only="wide ? undefined : view === 'problem' ? 'first' : 'second'">
                <!-- ===================== LEFT: problem ===================== -->
                <template #first>
                    <section class="flex h-full flex-col overflow-hidden">
                        <div class="flex min-h-11 shrink-0 items-stretch border-b border-line px-3">
                            <button v-for="t in tabs" :key="t.id" type="button" class="tab" :class="tab === t.id && 'tab-on'" :aria-pressed="tab === t.id" @click="tab = t.id">
                                {{ t.label }}
                            </button>
                        </div>

                        <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4 sm:p-6">
                            <!-- Description -->
                            <template v-if="tab === 'description'">
                                <div class="flex items-start justify-between gap-3">
                                    <h1 class="text-2xl font-semibold leading-tight">{{ problem.name }}</h1>
                                    <span v-if="localStatus === 'solved'" class="mt-1 flex shrink-0 items-center gap-1 text-sm font-medium text-ok">
                                        <Icon name="check" :size="16" stroke="2.5" /> Solved
                                    </span>
                                </div>
                                <div class="mt-1.5 flex flex-wrap items-baseline gap-x-4 text-sm text-muted">
                                    <DifficultyBadge :name="problem.difficulty?.difficulty" />
                                    <Link v-if="problem.course" :href="route('courses.show', problem.course.id)" class="-my-2.5 py-2.5 hover:text-fg hover:underline">{{ problem.course.name }}</Link>
                                    <span v-if="problem.topics.length">{{ problem.topics.map((t) => t.name).join(', ') }}</span>
                                </div>

                                <div class="prose-problem mt-5" v-html="problem.description"></div>

                                <div v-for="(ex, i) in problem.examples" :key="ex.id ?? i" class="mt-5">
                                    <h2 class="mb-2 font-semibold">Example {{ i + 1 }}</h2>
                                    <div class="grid grid-cols-2 gap-3">
                                        <div class="flex min-w-0 flex-col"><p class="mb-1 text-xs text-muted">Input</p><pre class="io flex-1">{{ ex.input }}</pre></div>
                                        <div class="flex min-w-0 flex-col"><p class="mb-1 text-xs text-muted">Output</p><pre class="io flex-1">{{ ex.output }}</pre></div>
                                    </div>
                                    <p v-if="ex.explaination" class="mt-2 text-muted">{{ ex.explaination }}</p>
                                </div>

                                <div v-if="problem.constraints?.length" class="mt-6">
                                    <h2 class="mb-2 font-semibold">Constraints</h2>
                                    <ul class="space-y-1">
                                        <li v-for="(c, i) in problem.constraints" :key="c.id ?? i"
                                            class="font-mono text-[14px] leading-6">{{ c.constraint }}</li>
                                    </ul>
                                </div>
                            </template>

                            <!-- Hints -->
                            <template v-else-if="tab === 'hints'">
                                <p class="mb-4 text-muted">Each hint gives away a little more. Open them one at a time.</p>
                                <div class="border-t border-line">
                                    <div v-for="(h, i) in problem.hints" :key="h.id ?? i" class="border-b border-line">
                                        <button type="button" class="flex w-full items-center justify-between py-3 text-left font-medium hover:text-brand" :aria-expanded="!!openHints[i]" @click="openHints[i] = !openHints[i]">
                                            Hint {{ i + 1 }}
                                            <Icon name="chevron-down" :size="16" class="text-faint transition-transform duration-300" :class="openHints[i] && 'rotate-180'" />
                                        </button>
                                        <div class="grid transition-[grid-template-rows] duration-300" :class="openHints[i] ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]'" :inert="!openHints[i]"><p class="overflow-hidden text-muted"><span class="block pb-4">{{ h.brief }}</span></p></div>
                                    </div>
                                </div>
                            </template>

                            <!-- Submissions -->
                            <template v-else>
                                <div v-if="loadingHistory && !history" class="flex justify-center py-10 text-faint"><Icon name="loader" class="animate-spin" /></div>
                                <div v-else-if="history && !history.length" class="text-muted">
                                    You have not submitted anything for this problem yet.
                                </div>
                                <table v-else-if="history" class="w-full">
                                    <thead><tr class="border-b border-line text-left text-xs text-faint"><th class="pb-2 font-medium">Status</th><th class="pb-2 font-medium">Language</th><th class="hidden pb-2 font-medium sm:table-cell">Runtime</th><th class="pb-2 text-right font-medium">Submitted</th></tr></thead>
                                    <tbody>
                                        <tr v-for="s in history" :key="s.id" class="cursor-pointer border-b border-line text-sm hover:bg-layer2/60" @click="openDetail(s)">
                                            <td class="py-2.5 pr-2"><button type="button" class="text-left font-medium" :class="statusMeta(s.status).cls">{{ statusMeta(s.status).label }}</button></td>
                                            <td class="py-2.5 text-muted">{{ LANGUAGES[s.language_id] }}</td>
                                            <td class="hidden py-2.5 text-muted sm:table-cell">{{ s.runtime_ms != null ? s.runtime_ms + ' ms' : '' }}</td>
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
                    <div class="h-full">
                        <SplitPane direction="vertical" :initial="62" :min="25" :max="85" storage-key="editor-right" :only="wide ? undefined : view === 'code' ? 'first' : 'second'">
                            <template #first>
                                <section class="flex h-full flex-col overflow-hidden">
                                    <div class="flex min-h-11 shrink-0 items-center justify-between gap-2 border-b border-line px-3">
                                        <select v-model="languageId" aria-label="Language" class="input !min-h-8 !w-auto !py-0 !text-xs font-medium">
                                            <option v-for="l in languages" :key="l.id" :value="l.id">{{ l.name }}</option>
                                        </select>
                                        <div class="flex items-center gap-0.5 text-muted">
                                            <button type="button" class="btn-ghost btn-sm !px-2" title="Smaller text" aria-label="Smaller text" @click="bump(-1)">A−</button>
                                            <button type="button" class="btn-ghost btn-sm !px-2" title="Larger text" aria-label="Larger text" @click="bump(1)">A+</button>
                                            <button type="button" class="btn-ghost btn-sm !px-2" @click="resetCode">Reset</button>
                                        </div>
                                    </div>
                                    <div class="relative min-h-0 flex-1 overflow-hidden">
                                        <CodeEditor ref="editorEl" v-model="code" :mode="language.ace" :font-size="fontSize" @run="run" @submit="submit" />
                                        <CodePrince v-if="wide" ref="prince" />
                                    </div>
                                    <!-- characters that phone keyboards bury two screens deep; mousedown.prevent keeps the keyboard open -->
                                    <div v-if="!wide" class="flex shrink-0 overflow-x-auto overscroll-contain border-t border-line bg-layer2" @mousedown.prevent>
                                        <button type="button" class="min-h-11 shrink-0 px-3.5 text-sm font-medium" @click="editorEl.type('\t')">Tab</button>
                                        <button type="button" class="min-h-11 shrink-0 px-3.5 text-sm font-medium" @click="editorEl.undo()">Undo</button>
                                        <button v-for="c in SYMBOLS" :key="c" type="button" class="min-h-11 min-w-10 shrink-0 font-mono text-base active:bg-layer3" @click="editorEl.type(c)">{{ c }}</button>
                                    </div>
                                </section>
                            </template>

                            <template #second>
                                <section class="relative flex h-full flex-col overflow-hidden">
                                    <div class="flex h-12 shrink-0 items-stretch justify-between border-b border-line pl-1 pr-3">
                                        <div class="flex items-stretch">
                                            <button v-for="[id, label] in [['testcase', 'Test cases'], ['result', 'Result']]" :key="id"
                                                type="button" class="tab" :class="consoleTab === id && 'tab-on'" :aria-pressed="consoleTab === id" @click="consoleTab = id">
                                                {{ label }}
                                            </button>
                                        </div>
                                        <div v-if="wide" class="flex items-center gap-2">
                                            <button type="button" class="btn-secondary btn-sm" :disabled="busy" title="Run on the sample test cases (Ctrl + ')" @click="run">
                                                <Icon :name="running ? 'loader' : 'play'" :size="14" :class="running && 'animate-spin'" /> Run
                                            </button>
                                            <button type="button" class="btn-primary btn-sm" :disabled="busy" title="Submit against all test cases (Ctrl + Enter)" @click="submit">
                                                <Icon v-if="submitting" name="loader" :size="14" class="animate-spin" /> Submit
                                            </button>
                                        </div>
                                    </div>

                                    <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4">
                                        <!-- testcase editor -->
                                        <template v-if="consoleTab === 'testcase'">
                                            <div class="mb-3 flex flex-wrap items-center gap-2">
                                                <div v-for="(c, i) in cases" :key="i" class="flex">
                                                    <button type="button" class="pick" :class="activeCase === i && '!border-fg !text-fg'" @click="activeCase = i">
                                                        Case {{ i + 1 }}
                                                    </button>
                                                    <button v-if="cases.length > 1 && activeCase === i" type="button" class="ml-0.5 min-w-8 rounded-md px-1 text-faint hover:text-danger" :aria-label="`Remove case ${i + 1}`" @click="removeCase(i)"><Icon name="x" :size="15" /></button>
                                                </div>
                                                <button v-if="cases.length < 5" type="button" class="btn-ghost btn-sm !px-2" @click="addCase"><Icon name="plus" :size="15" /> Add your own</button>
                                            </div>
                                            <label for="case-input" class="mb-1 block text-xs text-muted">Input (stdin)</label>
                                            <textarea id="case-input" v-model="cases[activeCase].input" rows="3" spellcheck="false" class="input resize-y font-mono !text-[14px] leading-6"></textarea>
                                            <template v-if="cases[activeCase].expected != null">
                                                <p class="mb-1 mt-3 text-xs text-muted">Expected output</p>
                                                <pre class="io">{{ cases[activeCase].expected }}</pre>
                                            </template>
                                        </template>

                                        <!-- results -->
                                        <template v-else>
                                            <p v-if="!resultKind" class="text-muted">Run tries your code on the cases above. Submit checks it against the hidden ones and saves the result.</p>
                                            <div v-else-if="resultKind === 'run' && running" class="flex items-center gap-3 py-6 text-info">
                                                <Icon name="loader" :size="20" class="animate-spin" /> Running your code
                                            </div>
                                            <ResultPanel v-else :kind="resultKind" :run="runResult" :submission="current" />
                                        </template>
                                    </div>
                                    <CodePrince v-if="!wide" ref="prince" />
                                </section>
                            </template>
                        </SplitPane>
                    </div>
                </template>
            </SplitPane>
          </div>
          <div v-if="!wide" class="grid shrink-0 grid-cols-2 gap-2.5 border-t border-line px-4 pb-[calc(0.6rem+env(safe-area-inset-bottom))] pt-2.5">
            <button type="button" class="btn-secondary !text-base" :disabled="busy" @click="run"><Icon :name="running ? 'loader' : 'play'" :size="16" :class="running && 'animate-spin'" /> Run</button>
            <button type="button" class="btn-primary !text-base" :disabled="busy" @click="submit"><Icon v-if="submitting" name="loader" :size="16" class="animate-spin" /> Submit</button>
          </div>
        </div>

        <!-- submission detail -->
        <Modal :show="!!detail" max-width="2xl" label="Submission" @close="detail = null">
            <div v-if="detail" class="p-6">
                <div class="flex items-start justify-between gap-4">
                    <div>
                        <p class="text-sm text-muted">{{ LANGUAGES[detail.language_id] }}, submitted {{ timeAgo(detail.created_at) }}</p>
                    </div>
                    <button type="button" class="btn-ghost btn-icon -mr-2 -mt-2" aria-label="Close" @click="detail = null"><Icon name="x" /></button>
                </div>
                <div class="mt-1"><ResultPanel kind="submit" :submission="detail" /></div>
                <p class="mb-1 mt-5 text-xs text-muted">Your code</p>
                <pre class="max-h-72 overflow-auto rounded-lg bg-layer2 p-3 font-mono text-[14px] leading-6">{{ detail.code }}</pre>
                <div class="mt-4 flex justify-end"><button type="button" class="btn-secondary" @click="loadCode(detail)">Open in the editor</button></div>
            </div>
        </Modal>
    </AppLayout>
</template>
