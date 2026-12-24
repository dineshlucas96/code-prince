<script setup>
import { ref } from 'vue';
import { Head, Link, router, useForm } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';

const props = defineProps({ problem: Object, testcases: Object, totals: Object });

const form = useForm({ file: null, mode: 'replace' });
const input = ref(null);
const dragging = ref(false);
const pick = (f) => { form.file = f; };
const onDrop = (e) => { dragging.value = false; if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); };
const upload = () => form.post(route('admin.problems.testcases.import', props.problem.id), {
    preserveScroll: true, forceFormData: true,
    onSuccess: () => { form.reset('file'); if (input.value) input.value.value = ''; },
});
const remove = (t) => confirm('Delete this test case?') && router.delete(route('admin.problems.testcases.destroy', [props.problem.id, t.id]), { preserveScroll: true });
const expanded = ref(null);
const preview = (s) => (s.length > 60 ? s.slice(0, 60).replace(/\n/g, ' ⏎ ') + '…' : s.replace(/\n/g, ' ⏎ '));
</script>

<template>
    <Head title="Test cases" />
    <AdminLayout title="Test cases" :subtitle="problem.name">
        <template #actions>
            <a v-if="totals.all" :href="route('admin.problems.testcases.export', problem.id)" class="btn-secondary btn-sm"><Icon name="download" :size="14" /> Export CSV</a>
        </template>
        <Link :href="route('admin.problems.edit', problem.id)" class="mb-4 inline-flex items-center gap-1 text-xs text-muted hover:text-fg"><Icon name="arrow-left" :size="14" /> Back to problem</Link>

        <div class="grid gap-5 lg:grid-cols-5">
            <!-- upload -->
            <form class="card p-5 lg:col-span-2" @submit.prevent="upload">
                <h3 class="font-semibold">Upload test cases</h3>
                <p class="mt-1 text-xs text-muted">One row per test case. The file needs a header row.</p>

                <div class="mt-4 overflow-hidden rounded-lg border border-line bg-layer2/50 font-mono text-[11px] leading-5">
                    <div class="grid grid-cols-3 border-b border-line bg-layer2 px-3 py-1.5 text-faint"><span>input</span><span>expected_output</span><span>is_sample</span></div>
                    <div class="grid grid-cols-3 px-3 py-1"><span>"3⏎1 2 3"</span><span>6</span><span>1</span></div>
                    <div class="grid grid-cols-3 px-3 py-1"><span>"2⏎5 5"</span><span>10</span><span>0</span></div>
                </div>
                <ul class="mt-3 space-y-1 text-xs text-muted">
                    <li><b class="text-fg">input</b> — text given to the program on stdin (multi-line cells are fine)</li>
                    <li><b class="text-fg">expected_output</b> — what it must print (surrounding whitespace is ignored)</li>
                    <li><b class="text-fg">is_sample</b> — 1 = shown to students and used by “Run”; 0 = hidden</li>
                </ul>
                <a :href="route('admin.testcases.template')" class="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-brand hover:underline"><Icon name="download" :size="13" /> Download template (.csv)</a>

                <div class="mt-4 cursor-pointer rounded-xl border-2 border-dashed px-4 py-7 text-center transition"
                    :class="dragging ? 'border-brand bg-brand/5' : 'border-line hover:border-faint'"
                    @click="input.click()" @dragover.prevent="dragging = true" @dragleave="dragging = false" @drop.prevent="onDrop">
                    <Icon name="upload" :size="22" class="mx-auto text-faint" />
                    <p class="mt-2 text-sm">
                        <span v-if="form.file" class="font-medium">{{ form.file.name }}</span>
                        <span v-else class="text-muted">Drop a .csv file here or <span class="text-brand">browse</span></span>
                    </p>
                    <input ref="input" type="file" accept=".csv,.txt" class="hidden" @input="pick($event.target.files[0])" />
                </div>

                <div class="mt-4 flex gap-4 text-sm">
                    <label class="flex items-center gap-2"><input v-model="form.mode" type="radio" value="replace" class="text-brand focus:ring-brand" /> Replace existing</label>
                    <label class="flex items-center gap-2"><input v-model="form.mode" type="radio" value="append" class="text-brand focus:ring-brand" /> Append</label>
                </div>

                <div v-if="Object.keys(form.errors).length" class="mt-4 rounded-lg bg-danger/10 p-3">
                    <p class="mb-1 text-sm font-medium text-danger">The file was not imported</p>
                    <ul class="list-disc space-y-0.5 pl-5 text-xs text-danger">
                        <li v-for="(m, k) in form.errors" :key="k">{{ m }}</li>
                    </ul>
                </div>

                <button class="btn-primary mt-5 w-full" :disabled="!form.file || form.processing">
                    <Icon :name="form.processing ? 'loader' : 'upload'" :size="16" :class="form.processing && 'animate-spin'" /> Import test cases
                </button>
            </form>

            <!-- list -->
            <section class="card overflow-hidden lg:col-span-3">
                <header class="flex items-center justify-between border-b border-line px-5 py-3.5">
                    <h3 class="font-semibold">Current test cases</h3>
                    <p class="text-xs text-muted"><b class="text-fg">{{ totals.all }}</b> total · <b class="text-fg">{{ totals.samples }}</b> sample</p>
                </header>
                <table v-if="testcases.data.length" class="w-full">
                    <thead class="border-b border-line bg-layer2/40"><tr><th class="th w-12">#</th><th class="th">Input</th><th class="th">Expected</th><th class="th w-20">Type</th><th class="th w-10"></th></tr></thead>
                    <tbody>
                        <template v-for="(t, i) in testcases.data" :key="t.id">
                            <tr class="table-row cursor-pointer" @click="expanded = expanded === t.id ? null : t.id">
                                <td class="td text-faint">{{ (testcases.from ?? 1) + i }}</td>
                                <td class="td font-mono text-xs">{{ preview(t.testcase) }}</td>
                                <td class="td font-mono text-xs text-muted">{{ preview(t.expected_output) }}</td>
                                <td class="td"><span class="chip" :class="t.is_trivial ? '!bg-info/10 !text-info' : ''">{{ t.is_trivial ? 'Sample' : 'Hidden' }}</span></td>
                                <td class="td"><button class="text-faint hover:text-danger" @click.stop="remove(t)"><Icon name="trash" :size="14" /></button></td>
                            </tr>
                            <tr v-if="expanded === t.id" class="border-b border-line bg-layer2/40">
                                <td></td>
                                <td class="px-4 py-3"><pre class="whitespace-pre-wrap font-mono text-xs">{{ t.testcase }}</pre></td>
                                <td class="px-4 py-3" colspan="3"><pre class="whitespace-pre-wrap font-mono text-xs">{{ t.expected_output }}</pre></td>
                            </tr>
                        </template>
                    </tbody>
                </table>
                <EmptyState v-else icon="flask" title="No test cases yet" text="Upload a CSV file to add test cases. Submissions cannot be judged without them." />
                <Pagination :meta="testcases" class="border-t border-line" />
            </section>
        </div>
    </AdminLayout>
</template>
