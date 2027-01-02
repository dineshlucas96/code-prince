<script setup>
import { ref } from 'vue';
import { Head, Link, router, useForm } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';
import { ask } from '@/Composables/useConfirm';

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
const remove = async (t) => (await ask({ title: 'Delete this test case?', text: 'This cannot be undone.', action: 'Delete', danger: true })) && router.delete(route('admin.problems.testcases.destroy', [props.problem.id, t.id]), { preserveScroll: true });
const expanded = ref(null);
const preview = (s) => (s.length > 60 ? s.slice(0, 60).replace(/\n/g, ' ⏎ ') + '…' : s.replace(/\n/g, ' ⏎ '));
</script>

<template>
    <Head title="Test cases" />
    <AdminLayout title="Test cases" :subtitle="problem.name">
        <template #actions>
            <a v-if="totals.all" :href="route('admin.problems.testcases.export', problem.id)" class="btn-secondary btn-sm"><Icon name="download" :size="14" /> Export CSV</a>
        </template>
        <Link :href="route('admin.problems.edit', problem.id)" class="back-link"><Icon name="arrow-left" :size="15" /> Edit problem</Link>

        <div class="grid items-start gap-x-12 gap-y-10 lg:grid-cols-[1fr_1.4fr]">
            <!-- upload -->
            <form class="card min-w-0 p-5" @submit.prevent="upload">
                <h2 class="text-lg font-semibold">Import from CSV</h2>
                <p class="mt-1 text-sm text-muted">One row per test case. The file needs a header row.</p>

                <div class="mt-4 overflow-hidden rounded-lg border border-line font-mono text-[14px] leading-6">
                    <div class="grid grid-cols-[1fr_1.5fr_1fr] gap-x-2 border-b border-line bg-layer2 px-3 py-1.5 text-faint"><span>input</span><span>expected_output</span><span>is_sample</span></div>
                    <div class="grid grid-cols-[1fr_1.5fr_1fr] gap-x-2 px-3 py-1"><span>"3⏎1 2 3"</span><span>6</span><span>1</span></div>
                    <div class="grid grid-cols-[1fr_1.5fr_1fr] gap-x-2 px-3 py-1"><span>"2⏎5 5"</span><span>10</span><span>0</span></div>
                </div>
                <ul class="mt-4 space-y-1.5 text-sm text-muted">
                    <li><b class="font-medium text-fg">input</b> is given to the program on stdin. Cells can have several lines.</li>
                    <li><b class="font-medium text-fg">expected_output</b> is what it must print. Trailing whitespace is ignored.</li>
                    <li><b class="font-medium text-fg">is_sample</b> is 1 for cases students can see and Run, 0 for hidden ones.</li>
                </ul>
                <a :href="route('admin.testcases.template')" class="link mt-3 inline-block text-sm">Download a template</a>

                <button type="button" class="mt-4 block w-full rounded-lg border border-dashed px-4 py-6 text-center text-sm transition-colors"
                    :class="dragging ? 'border-brand bg-brand/5' : 'border-faint/60 hover:bg-layer2/60'"
                    @click="input.click()" @dragover.prevent="dragging = true" @dragleave="dragging = false" @drop.prevent="onDrop">
                    <span v-if="form.file" class="break-all font-medium">{{ form.file.name }}</span>
                    <span v-else class="text-muted">Drop a CSV file here, or <span class="link">choose one</span></span>
                </button>
                <input ref="input" type="file" accept=".csv,.txt" class="hidden" @input="pick($event.target.files[0])" />

                <div class="mt-4 flex gap-4 text-sm">
                    <label class="flex items-center gap-2"><input v-model="form.mode" type="radio" value="replace" /> Replace existing</label>
                    <label class="flex items-center gap-2"><input v-model="form.mode" type="radio" value="append" /> Add to existing</label>
                </div>

                <div v-if="Object.keys(form.errors).length" class="mt-4 rounded-lg bg-danger/10 p-3">
                    <p class="mb-1 text-sm font-medium text-danger">The file was not imported</p>
                    <ul class="list-disc space-y-0.5 pl-5 text-xs text-danger">
                        <li v-for="(m, k) in form.errors" :key="k">{{ m }}</li>
                    </ul>
                </div>

                <button class="btn-primary mt-5 w-full" :disabled="!form.file || form.processing">
                    <Icon v-if="form.processing" name="loader" :size="16" class="animate-spin" /> Import test cases
                </button>
            </form>

            <!-- list -->
            <section class="min-w-0">
                <h2 class="section-title mb-3">{{ totals.all }} test {{ totals.all === 1 ? 'case' : 'cases' }}<span v-if="totals.all" class="font-normal text-muted">, {{ totals.samples }} shown to students</span></h2>
                <div class="sheet"><table v-if="testcases.data.length">
                    <thead><tr><th class="th hidden w-12 sm:table-cell">#</th><th class="th">Input</th><th class="th">Expected</th><th class="th w-20">Type</th><th class="th w-10"><span class="sr-only">Actions</span></th></tr></thead>
                    <tbody>
                        <template v-for="(t, i) in testcases.data" :key="t.id">
                            <tr class="ruled cursor-pointer hover:bg-layer2/60" @click="expanded = expanded === t.id ? null : t.id">
                                <td class="td hidden text-faint sm:table-cell">{{ (testcases.from ?? 1) + i }}</td>
                                <td class="td break-words font-mono max-sm:break-all text-[14px]">{{ preview(t.testcase) }}</td>
                                <td class="td break-words font-mono max-sm:break-all text-[14px] text-muted">{{ preview(t.expected_output) }}</td>
                                <td class="td"><span class="text-sm" :class="t.is_trivial ? 'text-info' : 'text-muted'">{{ t.is_trivial ? 'Sample' : 'Hidden' }}</span></td>
                                <td class="td"><button type="button" class="btn-ghost btn-icon hover:!text-danger" aria-label="Delete test case" @click.stop="remove(t)"><Icon name="trash" :size="16" /></button></td>
                            </tr>
                            <tr v-if="expanded === t.id" class="border-b border-line bg-layer2/40">
                                <td class="hidden sm:table-cell"></td>
                                <td class="px-4 py-3"><pre class="whitespace-pre-wrap font-mono text-xs">{{ t.testcase }}</pre></td>
                                <td class="px-4 py-3" colspan="3"><pre class="whitespace-pre-wrap font-mono text-xs">{{ t.expected_output }}</pre></td>
                            </tr>
                        </template>
                    </tbody>
                </table>
                <EmptyState v-else title="No test cases yet" text="Submissions to this problem cannot be judged until you import some." /></div>
                <Pagination :meta="testcases" />
            </section>
        </div>
    </AdminLayout>
</template>
