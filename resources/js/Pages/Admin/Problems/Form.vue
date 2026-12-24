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
const section = 'card p-5';
</script>

<template>
    <Head :title="editing ? 'Edit problem' : 'New problem'" />
    <AdminLayout :title="editing ? 'Edit problem' : 'New problem'" :subtitle="editing ? p.name : 'Define the statement, examples and starter code'">
        <template #actions>
            <Link :href="route('admin.problems.index')" class="btn-ghost btn-sm">Cancel</Link>
            <button class="btn-primary btn-sm" :disabled="form.processing" @click="save"><Icon name="check" :size="15" /> {{ editing ? 'Save changes' : 'Create problem' }}</button>
        </template>

        <div v-if="!courses.length" class="card p-8 text-center">
            <p class="font-medium">Create a course first</p>
            <p class="mt-1 text-muted">Every problem belongs to a course.</p>
            <Link :href="route('admin.courses.index')" class="btn-primary mt-4">Go to courses</Link>
        </div>

        <form v-else class="mx-auto max-w-4xl space-y-5" @submit.prevent="save">
            <!-- test cases status (edit only) -->
            <div v-if="editing" class="card flex flex-wrap items-center justify-between gap-3 p-4"
                :class="!p.testcase_total && '!border-danger/40 !bg-danger/5'">
                <div class="flex items-center gap-3">
                    <span class="flex h-10 w-10 items-center justify-center rounded-lg" :class="p.testcase_total ? 'bg-ok/10 text-ok' : 'bg-danger/10 text-danger'"><Icon name="flask" /></span>
                    <div>
                        <p class="font-medium">{{ p.testcase_total ? `${p.testcase_total} test cases (${p.testcase_samples} sample)` : 'No test cases yet' }}</p>
                        <p class="text-xs text-muted">{{ p.testcase_total ? 'Upload a new CSV to replace or add to them.' : 'Students cannot submit until you upload test cases.' }}</p>
                    </div>
                </div>
                <Link :href="route('admin.problems.testcases', p.id)" class="btn-secondary"><Icon name="upload" :size="15" /> Manage test cases</Link>
            </div>
            <p v-else class="rounded-lg bg-info/10 px-4 py-3 text-xs text-info">After creating the problem you will be taken to the next step, where you can upload its test cases as a CSV file.</p>

            <!-- basics -->
            <section :class="section">
                <h2 class="mb-4 font-semibold">Basics</h2>
                <div class="grid gap-4 sm:grid-cols-2">
                    <div class="sm:col-span-2">
                        <label class="label">Title</label>
                        <input v-model="form.name" class="input" placeholder="e.g. Two Sum" required />
                        <p v-if="err('name')" class="field-error">{{ err('name') }}</p>
                    </div>
                    <div>
                        <label class="label">Course</label>
                        <select v-model="form.course_id" class="input">
                            <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} — {{ c.name }}</option>
                        </select>
                        <p v-if="err('course_id')" class="field-error">{{ err('course_id') }}</p>
                    </div>
                    <div>
                        <label class="label">Difficulty</label>
                        <select v-model="form.difficulty_id" class="input">
                            <option v-for="d in difficulties" :key="d.id" :value="d.id">{{ d.difficulty }}</option>
                        </select>
                    </div>
                    <div class="sm:col-span-2">
                        <label class="label">Topics <span class="text-faint">(from the selected course)</span></label>
                        <div v-if="topics.length" class="flex flex-wrap gap-2">
                            <label v-for="t in topics" :key="t.id" class="cursor-pointer select-none rounded-full border px-3 py-1 text-xs transition"
                                :class="form.topic_ids.includes(t.id) ? 'border-brand bg-brand/10 text-brand' : 'border-line text-muted hover:text-fg'">
                                <input v-model="form.topic_ids" type="checkbox" :value="t.id" class="hidden" /> {{ t.name }}
                            </label>
                        </div>
                        <p v-else class="text-xs text-muted">This course has no topics yet. Add some on the course page.</p>
                    </div>
                    <div>
                        <label class="label">Time limit (seconds)</label>
                        <input v-model.number="limitsSeconds" type="number" min="0.1" max="15" step="0.1" class="input" />
                        <p v-if="err('time_limit_ms')" class="field-error">{{ err('time_limit_ms') }}</p>
                    </div>
                    <div>
                        <label class="label">Memory limit (MB)</label>
                        <input v-model.number="memoryMb" type="number" min="16" max="1024" class="input" />
                    </div>
                    <label class="flex items-center gap-2 sm:col-span-2">
                        <input v-model="form.is_published" type="checkbox" class="rounded border-line bg-layer2 text-brand focus:ring-brand focus:ring-offset-0" />
                        Published <span class="text-xs text-faint">(drafts are only visible to admins)</span>
                    </label>
                </div>
            </section>

            <!-- statement -->
            <section :class="section">
                <div class="mb-3 flex items-center justify-between">
                    <h2 class="font-semibold">Problem statement</h2>
                    <div class="flex rounded-lg bg-layer2 p-0.5 text-xs">
                        <button type="button" class="rounded-md px-3 py-1" :class="!preview ? 'bg-layer1 text-fg shadow-sm' : 'text-muted'" @click="preview = false">Write</button>
                        <button type="button" class="rounded-md px-3 py-1" :class="preview ? 'bg-layer1 text-fg shadow-sm' : 'text-muted'" @click="preview = true">Preview</button>
                    </div>
                </div>
                <template v-if="!preview">
                    <div class="mb-2 flex flex-wrap gap-1">
                        <button v-for="[label, title, [o, c]] in tools" :key="title" type="button" :title="title" class="btn-secondary btn-sm font-mono" @click="wrap(o, c)">{{ label }}</button>
                    </div>
                    <textarea ref="area" v-model="form.description" rows="12" class="input font-mono text-[13px]" placeholder="<p>Describe the problem. HTML is supported. Explain the input and output format.</p>" required></textarea>
                </template>
                <div v-else class="prose-problem min-h-[16rem] rounded-lg border border-line bg-layer2/40 p-4" v-html="form.description || '<p class=\'text-faint\'>Nothing to preview yet.</p>'"></div>
                <p v-if="err('description')" class="field-error">{{ err('description') }}</p>
                <p class="mt-2 text-xs text-faint">Programs read from standard input and write to standard output. Describe the exact input/output format here.</p>
            </section>

            <!-- examples -->
            <section :class="section">
                <div class="mb-4 flex items-center justify-between">
                    <h2 class="font-semibold">Examples</h2>
                    <button type="button" class="btn-secondary btn-sm" @click="add(form.examples, { input: '', output: '', explaination: '' })"><Icon name="plus" :size="14" /> Add example</button>
                </div>
                <div class="space-y-4">
                    <div v-for="(ex, i) in form.examples" :key="i" class="rounded-lg border border-line p-4">
                        <div class="mb-3 flex items-center justify-between"><span class="text-xs font-medium text-muted">Example {{ i + 1 }}</span>
                            <button type="button" class="text-faint hover:text-danger" @click="del(form.examples, i)"><Icon name="trash" :size="14" /></button></div>
                        <div class="grid gap-3 sm:grid-cols-2">
                            <div><label class="label">Input</label><textarea v-model="ex.input" rows="3" class="input font-mono text-xs" required></textarea><p v-if="err(`examples.${i}.input`)" class="field-error">{{ err(`examples.${i}.input`) }}</p></div>
                            <div><label class="label">Output</label><textarea v-model="ex.output" rows="3" class="input font-mono text-xs" required></textarea></div>
                            <div class="sm:col-span-2"><label class="label">Explanation <span class="text-faint">(optional)</span></label><input v-model="ex.explaination" class="input" /></div>
                        </div>
                    </div>
                    <p v-if="!form.examples.length" class="text-muted">No examples. Most problems should have at least one.</p>
                </div>
            </section>

            <!-- constraints + hints -->
            <div class="grid gap-5 md:grid-cols-2">
                <section :class="section">
                    <div class="mb-3 flex items-center justify-between"><h2 class="font-semibold">Constraints</h2>
                        <button type="button" class="btn-secondary btn-sm" @click="add(form.constraints, '')"><Icon name="plus" :size="14" /></button></div>
                    <div class="space-y-2">
                        <div v-for="(c, i) in form.constraints" :key="i" class="flex gap-2">
                            <input v-model="form.constraints[i]" class="input font-mono text-xs" placeholder="1 <= n <= 10^5" />
                            <button type="button" class="text-faint hover:text-danger" @click="del(form.constraints, i)"><Icon name="x" :size="15" /></button>
                        </div>
                        <p v-if="!form.constraints.length" class="text-xs text-muted">None added.</p>
                    </div>
                </section>
                <section :class="section">
                    <div class="mb-3 flex items-center justify-between"><h2 class="font-semibold">Hints</h2>
                        <button type="button" class="btn-secondary btn-sm" @click="add(form.hints, '')"><Icon name="plus" :size="14" /></button></div>
                    <div class="space-y-2">
                        <div v-for="(h, i) in form.hints" :key="i" class="flex gap-2">
                            <textarea v-model="form.hints[i]" rows="2" class="input text-xs" :placeholder="`Hint ${i + 1}`"></textarea>
                            <button type="button" class="self-start text-faint hover:text-danger" @click="del(form.hints, i)"><Icon name="x" :size="15" /></button>
                        </div>
                        <p v-if="!form.hints.length" class="text-xs text-muted">None added.</p>
                    </div>
                </section>
            </div>

            <!-- starter code -->
            <section :class="section">
                <h2 class="mb-1 font-semibold">Starter code</h2>
                <p class="mb-3 text-xs text-muted">Pre-filled in the student's editor. Leave a language empty to start with a blank editor.</p>
                <div class="mb-3 flex flex-wrap gap-1.5">
                    <button v-for="l in languages" :key="l.id" type="button" class="rounded-lg px-3 py-1.5 text-xs font-medium transition"
                        :class="lang === l.id ? 'bg-layer3 text-fg' : 'bg-layer2 text-muted hover:text-fg'" @click="lang = l.id">
                        {{ l.name }} <span v-if="form.scaffolds[l.id]" class="ml-1 inline-block h-1.5 w-1.5 rounded-full bg-ok"></span>
                    </button>
                </div>
                <textarea v-model="form.scaffolds[lang]" rows="10" spellcheck="false" class="input font-mono text-[13px]" placeholder="// starter code for this language"></textarea>
            </section>


            <!-- test cases (new problems only) -->
            <section v-if="!editing" :class="section">
                <h2 class="mb-1 font-semibold">Test cases</h2>
                <p class="mb-3 text-xs text-muted">Upload a CSV with columns <span class="font-mono">input, expected_output, is_sample</span>. Rows marked <span class="font-mono">1</span> are shown to students; the rest stay hidden and are used when they Submit.
                    Without test cases a problem cannot be judged. You can also add them later from the problem's Tests page.</p>
                <div class="flex flex-wrap items-center gap-3">
                    <input type="file" accept=".csv,.txt" @input="form.testcases_file = $event.target.files[0]"
                        class="block text-xs text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-layer2 file:px-3 file:py-2 file:text-xs file:font-medium file:text-fg hover:file:bg-layer3" />
                    <a :href="route('admin.testcases.template')" class="btn-secondary btn-sm"><Icon name="download" :size="14" /> CSV template</a>
                </div>
                <p v-if="!form.testcases_file" class="mt-3 text-xs text-medium">No file chosen yet. You will be taken to the Tests page to upload one after saving.</p>
                <ul v-if="err('testcases_file')" class="field-error mt-2 space-y-0.5"><li v-for="(m, i) in [].concat(err('testcases_file'))" :key="i">{{ m }}</li></ul>
            </section>

            <div class="flex justify-end gap-2 pb-6">
                <Link :href="route('admin.problems.index')" class="btn-ghost">Cancel</Link>
                <button class="btn-primary" :disabled="form.processing">{{ editing ? 'Save changes' : 'Create problem' }}</button>
            </div>
        </form>
    </AdminLayout>
</template>
