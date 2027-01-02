<script setup>
import { computed, ref, watch } from 'vue';
import { Head, Link, useForm } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';

const props = defineProps({
    problem: Object,             // null when creating
    courses: Array,              // [{ id, code, name, topics: [{id,name}] }]
    difficulties: Array,
    languages: Array,
    preselectedCourse: Number,
});

const editing = !!props.problem;
const p = props.problem;

const form = useForm({
    course_id: p?.course_id ?? props.preselectedCourse ?? props.courses[0]?.id ?? '',
    name: p?.name ?? '',
    difficulty_id: p?.difficulty_id ?? props.difficulties[0]?.id ?? 1,
    description: p?.description ?? '',
    is_published: p?.is_published ?? true,
    time_limit_ms: p?.time_limit_ms ?? 2000,
    memory_limit_kb: p?.memory_limit_kb ?? 262144,
    topic_ids: p?.topic_ids ?? [],
    examples: p?.examples ?? [{ input: '', output: '', explaination: '' }],
    constraints: p?.constraints ?? [],
    hints: p?.hints ?? [],
    scaffolds: { ...(p?.scaffolds ?? {}) },
    testcases_file: null,
});

const topics = computed(() => props.courses.find((c) => c.id == form.course_id)?.topics ?? []);
watch(() => form.course_id, () => { form.topic_ids = form.topic_ids.filter((id) => topics.value.some((t) => t.id === id)); });

const save = () => {
    const opts = { preserveScroll: true };
    editing ? form.put(route('admin.problems.update', p.id), opts) : form.post(route('admin.problems.store'), { ...opts, forceFormData: true });
};

/* statement editor */
const preview = ref(false);
const area = ref(null);
const wrap = (open, close = '') => {
    const el = area.value;
    const [s, e] = [el.selectionStart, el.selectionEnd];
    const sel = form.description.slice(s, e);
    form.description = form.description.slice(0, s) + open + sel + close + form.description.slice(e);
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(s + open.length, s + open.length + sel.length); });
};
const tools = [
    ['<b>', 'Bold', ['<b>', '</b>']], ['<code>', 'Inline code', ['<code>', '</code>']],
    ['<pre>', 'Code block', ['<pre><code>', '</code></pre>']], ['• list', 'Bullet list', ['<ul>\n  <li>', '</li>\n</ul>']], ['¶', 'Paragraph', ['<p>', '</p>']],
];

const lang = ref(props.languages[0].id);
const err = (k) => form.errors[k];
const add = (arr, v) => arr.push(v);
const del = (arr, i) => arr.splice(i, 1);
const limitsSeconds = computed({ get: () => form.time_limit_ms / 1000, set: (v) => (form.time_limit_ms = Math.round(v * 1000)) });
const memoryMb = computed({ get: () => Math.round(form.memory_limit_kb / 1024), set: (v) => (form.memory_limit_kb = v * 1024) });
const section = 'border-t-2 border-rule pt-5';
</script>

<template>
    <Head :title="editing ? 'Edit problem' : 'New problem'" />
    <AdminLayout :title="editing ? 'Edit problem' : 'New problem'" :subtitle="editing ? p.name : null">
        <template #actions>
            <Link :href="route('admin.problems.index')" class="btn-ghost btn-sm max-sm:!hidden">Cancel</Link>
            <button class="btn-primary btn-sm" :disabled="form.processing" @click="save">{{ editing ? 'Save changes' : 'Create problem' }}</button>
        </template>

        <div v-if="!courses.length" class="max-w-md">
            <p class="section-title">Create a course first</p>
            <p class="mt-1 text-muted">Every problem belongs to a course.</p>
            <Link :href="route('admin.courses.index')" class="btn-primary mt-4">Go to courses</Link>
        </div>

        <form v-else class="max-w-4xl space-y-12" @submit.prevent="save">
            <!-- test cases status (edit only) -->
            <div v-if="editing" class="card flex flex-wrap items-center justify-between gap-3 p-4"
                :class="!p.testcase_total && '!border-danger/40 !bg-danger/5'">
                <div class="flex items-center gap-3">
                    <div>
                        <p class="font-medium">{{ p.testcase_total ? `${p.testcase_total} test cases, ${p.testcase_samples} shown to students` : 'No test cases yet' }}</p>
                        <p class="text-sm text-muted">{{ p.testcase_total ? 'Import a CSV to replace or add to them.' : 'Submissions cannot be judged until you import some.' }}</p>
                    </div>
                </div>
                <Link :href="route('admin.problems.testcases', p.id)" class="btn-secondary">Manage test cases</Link>
            </div>

            <!-- basics -->
            <section :class="section">
                <h2 class="section-title mb-4">Basics</h2>
                <div class="grid gap-4 sm:grid-cols-2">
                    <div class="sm:col-span-2">
                        <label class="label" for="f-name">Title</label>
                        <input id="f-name" v-model="form.name" class="input" placeholder="Two Sum" required />
                        <p v-if="err('name')" class="field-error">{{ err('name') }}</p>
                    </div>
                    <div>
                        <label class="label" for="f-course_id">Course</label>
                        <select id="f-course_id" v-model="form.course_id" class="input">
                            <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} {{ c.name }}</option>
                        </select>
                        <p v-if="err('course_id')" class="field-error">{{ err('course_id') }}</p>
                    </div>
                    <div>
                        <label class="label" for="f-difficulty_id">Difficulty</label>
                        <select id="f-difficulty_id" v-model="form.difficulty_id" class="input">
                            <option v-for="d in difficulties" :key="d.id" :value="d.id">{{ d.difficulty }}</option>
                        </select>
                    </div>
                    <div class="sm:col-span-2">
                        <label class="label">Topics <span class="font-normal text-faint">(from the selected course)</span></label>
                        <div v-if="topics.length" class="flex flex-wrap gap-2">
                            <label v-for="t in topics" :key="t.id" class="pick" :class="form.topic_ids.includes(t.id) && 'pick-on'">
                                <input v-model="form.topic_ids" type="checkbox" :value="t.id" class="sr-only" /> {{ t.name }}
                            </label>
                        </div>
                        <p v-else class="text-xs text-muted">This course has no topics yet. Add some on the course page.</p>
                    </div>
                    <div>
                        <label class="label" for="f-limitsseconds">Time limit (seconds)</label>
                        <input id="f-limitsseconds" v-model.number="limitsSeconds" type="number" min="0.1" max="15" step="0.1" class="input" />
                        <p v-if="err('time_limit_ms')" class="field-error">{{ err('time_limit_ms') }}</p>
                    </div>
                    <div>
                        <label class="label" for="f-memorymb">Memory limit (MB)</label>
                        <input id="f-memorymb" v-model.number="memoryMb" type="number" min="16" max="1024" class="input" />
                    </div>
                    <label class="flex items-center gap-2 sm:col-span-2">
                        <input v-model="form.is_published" type="checkbox" />
                        Published <span class="text-sm text-faint">(only admins can see drafts)</span>
                    </label>
                </div>
            </section>

            <!-- statement -->
            <section :class="section">
                <div class="mb-3 flex items-center justify-between">
                    <h2 class="section-title">Problem statement</h2>
                    <div class="flex rounded-lg bg-layer2 p-0.5 text-xs">
                        <button type="button" class="min-h-11 rounded-md px-3 py-1 font-medium sm:min-h-0" :class="!preview ? 'bg-layer1 text-fg shadow-sm' : 'text-muted'" @click="preview = false">Write</button>
                        <button type="button" class="min-h-11 rounded-md px-3 py-1 font-medium sm:min-h-0" :class="preview ? 'bg-layer1 text-fg shadow-sm' : 'text-muted'" @click="preview = true">Preview</button>
                    </div>
                </div>
                <template v-if="!preview">
                    <div class="mb-2 flex flex-wrap gap-1">
                        <button v-for="[label, title, [o, c]] in tools" :key="title" type="button" :title="title" class="btn-secondary btn-sm font-mono" @click="wrap(o, c)">{{ label }}</button>
                    </div>
                    <textarea ref="area" v-model="form.description" rows="12" class="input font-mono text-[14px]" aria-label="Problem statement (HTML)" placeholder="<p>You are given an integer <code>n</code>…</p>" required></textarea>
                </template>
                <div v-else class="prose-problem min-h-[16rem] rounded-lg border border-line bg-layer2/40 p-4" v-html="form.description || '<p class=\'text-faint\'>Nothing to preview yet.</p>'"></div>
                <p v-if="err('description')" class="field-error">{{ err('description') }}</p>
                <p class="mt-2 text-xs text-faint">Programs read standard input and write standard output, so describe both formats exactly.</p>
            </section>

            <!-- examples -->
            <section :class="section">
                <div class="mb-4 flex items-center justify-between">
                    <h2 class="section-title">Examples</h2>
                    <button type="button" class="btn-secondary btn-sm" @click="add(form.examples, { input: '', output: '', explaination: '' })"><Icon name="plus" :size="14" /> Add example</button>
                </div>
                <div class="space-y-4">
                    <div v-for="(ex, i) in form.examples" :key="i" class="border-b border-line pb-5 last:border-0">
                        <div class="mb-2 flex items-center justify-between"><span class="font-medium">Example {{ i + 1 }}</span>
                            <button type="button" class="btn-ghost btn-sm hover:!text-danger" @click="del(form.examples, i)">Remove</button></div>
                        <div class="grid gap-3 sm:grid-cols-2">
                            <div><label class="label" :for="`ex-${i}-input`">Input</label><textarea :id="`ex-${i}-input`" v-model="ex.input" rows="3" class="input font-mono text-[14px]" required></textarea><p v-if="err(`examples.${i}.input`)" class="field-error">{{ err(`examples.${i}.input`) }}</p></div>
                            <div><label class="label" :for="`ex-${i}-output`">Output</label><textarea :id="`ex-${i}-output`" v-model="ex.output" rows="3" class="input font-mono text-[14px]" required></textarea></div>
                            <div class="sm:col-span-2"><label class="label" :for="`ex-${i}-explaination`">Explanation <span class="font-normal text-faint">(optional)</span></label><input :id="`ex-${i}-explaination`" v-model="ex.explaination" class="input" /></div>
                        </div>
                    </div>
                    <p v-if="!form.examples.length" class="text-muted">No examples. Students find at least one useful.</p>
                </div>
            </section>

            <!-- constraints + hints -->
            <div class="grid gap-12 md:grid-cols-2">
                <section :class="section">
                    <div class="mb-3 flex items-center justify-between"><h2 class="section-title">Constraints</h2>
                        <button type="button" class="btn-secondary btn-sm" @click="add(form.constraints, '')"><Icon name="plus" :size="14" /> Add</button></div>
                    <div class="space-y-2">
                        <div v-for="(c, i) in form.constraints" :key="i" class="flex gap-2">
                            <input v-model="form.constraints[i]" class="input font-mono text-[14px]" placeholder="1 <= n <= 10^5" />
                            <button type="button" class="btn-ghost btn-icon hover:!text-danger" aria-label="Remove constraint" @click="del(form.constraints, i)"><Icon name="x" :size="15" /></button>
                        </div>
                        <p v-if="!form.constraints.length" class="text-sm text-muted">None added.</p>
                    </div>
                </section>
                <section :class="section">
                    <div class="mb-3 flex items-center justify-between"><h2 class="section-title">Hints</h2>
                        <button type="button" class="btn-secondary btn-sm" @click="add(form.hints, '')"><Icon name="plus" :size="14" /> Add</button></div>
                    <div class="space-y-2">
                        <div v-for="(h, i) in form.hints" :key="i" class="flex gap-2">
                            <textarea v-model="form.hints[i]" rows="2" class="input" :placeholder="`Hint ${i + 1}`"></textarea>
                            <button type="button" class="btn-ghost btn-icon self-start hover:!text-danger" aria-label="Remove hint" @click="del(form.hints, i)"><Icon name="x" :size="15" /></button>
                        </div>
                        <p v-if="!form.hints.length" class="text-sm text-muted">None added.</p>
                    </div>
                </section>
            </div>

            <!-- starter code -->
            <section :class="section">
                <h2 class="section-title mb-1">Starter code</h2>
                <p class="mb-3 text-sm text-muted">Pre-filled in the student's editor. Leave a language empty to start with a blank editor.</p>
                <div class="mb-3 flex flex-wrap gap-1.5">
                    <button v-for="l in languages" :key="l.id" type="button" class="pick" :class="lang === l.id && 'pick-on'" :aria-pressed="lang === l.id" @click="lang = l.id">
                        {{ l.name }}<span v-if="!form.scaffolds[l.id]" class="font-normal opacity-75"> (empty)</span>
                    </button>
                </div>
                <textarea v-model="form.scaffolds[lang]" rows="10" spellcheck="false" class="input font-mono text-[14px]" aria-label="Starter code"></textarea>
            </section>

            <!-- test cases (new problems only) -->
            <section v-if="!editing" :class="section">
                <h2 class="section-title mb-1">Test cases</h2>
                <p class="mb-3 max-w-[70ch] text-sm text-muted">Upload a CSV with columns <span class="font-mono">input, expected_output, is_sample</span>. Students can see rows marked <span class="font-mono">1</span>; the rest stay hidden and are used when they submit.
                    You can also skip this and add test cases after creating the problem.</p>
                <div class="flex flex-wrap items-center gap-3">
                    <input type="file" accept=".csv,.txt" aria-label="Test cases CSV" @input="form.testcases_file = $event.target.files[0]"
                        class="file-input" />
                    <a :href="route('admin.testcases.template')" class="btn-secondary btn-sm"><Icon name="download" :size="14" /> CSV template</a>
                </div>
                <ul v-if="err('testcases_file')" class="field-error mt-2 space-y-0.5"><li v-for="(m, i) in [].concat(err('testcases_file'))" :key="i">{{ m }}</li></ul>
            </section>

            <div class="flex justify-end gap-2 pb-6">
                <Link :href="route('admin.problems.index')" class="btn-ghost">Cancel</Link>
                <button class="btn-primary" :disabled="form.processing">{{ editing ? 'Save changes' : 'Create problem' }}</button>
            </div>
        </form>
    </AdminLayout>
</template>
