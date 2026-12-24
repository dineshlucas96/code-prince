<script setup>
import { ref } from 'vue';
import { Head, Link, router, useForm } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import EmptyState from '@/Components/EmptyState.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';

const props = defineProps({ course: Object, topics: Array, problems: Array, students: Array });

const settings = useForm({ code: props.course.code, name: props.course.name, description: props.course.description ?? '', is_active: !!props.course.is_active });
const saveSettings = () => settings.put(route('admin.courses.update', props.course.id), { preserveScroll: true });

const topic = useForm({ name: '' });
const addTopic = () => topic.post(route('admin.courses.topics.store', props.course.id), { preserveScroll: true, onSuccess: () => topic.reset() });
const delTopic = (t) => confirm(`Delete topic "${t.name}"? Problems stay in the course.`) && router.delete(route('admin.topics.destroy', t.id), { preserveScroll: true });

const enroll = useForm({ emails: '', file: null });
const fileInput = ref(null);
const addStudents = () => enroll.post(route('admin.courses.students.add', props.course.id), {
    forceFormData: true, preserveScroll: true,
    onSuccess: () => { enroll.reset(); if (fileInput.value) fileInput.value.value = ''; },
});
const removeStudent = (s) => confirm(`Remove ${s.name} from this course?`) && router.delete(route('admin.courses.students.remove', { course: props.course.id, user: s.id }), { preserveScroll: true });

const deleteCourse = () => confirm(`Delete course ${props.course.code}? This cannot be undone.`) && router.delete(route('admin.courses.destroy', props.course.id));
</script>

<template>
    <Head :title="course.code" />
    <AdminLayout :title="course.name" :subtitle="course.code">
        <template #actions>
            <Link :href="route('admin.problems.create', { course: course.id })" class="btn-primary btn-sm"><Icon name="plus" :size="15" /> Add problem</Link>
        </template>

        <div class="grid gap-6 lg:grid-cols-3">
            <div class="space-y-6 lg:col-span-2">
                <section class="card overflow-hidden">
                    <header class="border-b border-line px-5 py-3.5 font-semibold">Problems ({{ problems.length }})</header>
                    <table v-if="problems.length" class="w-full">
                        <thead><tr class="border-b border-line"><th class="th">Problem</th><th class="th">Difficulty</th><th class="th text-right">Tests</th><th class="th">Status</th><th class="th"></th></tr></thead>
                        <tbody>
                            <tr v-for="p in problems" :key="p.id" class="table-row">
                                <td class="td font-medium">{{ p.name }}</td>
                                <td class="td"><DifficultyBadge :name="p.difficulty?.difficulty" /></td>
                                <td class="td text-right tabular-nums text-muted">{{ p.testcases_count }}</td>
                                <td class="td"><span class="chip" :class="p.is_published ? '!bg-ok/10 !text-ok' : ''">{{ p.is_published ? 'Published' : 'Draft' }}</span></td>
                                <td class="td text-right whitespace-nowrap">
                                    <Link :href="route('admin.problems.testcases', p.id)" class="btn-ghost btn-sm"><Icon name="flask" :size="14" /> Tests</Link>
                                    <Link :href="route('admin.problems.edit', p.id)" class="btn-ghost btn-sm"><Icon name="edit" :size="14" /></Link>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                    <EmptyState v-else icon="code" title="No problems in this course" text="Add a problem, then upload its test cases from a CSV file." />
                </section>

                <section class="card overflow-hidden">
                    <header class="border-b border-line px-5 py-3.5 font-semibold">Students ({{ students.length }})</header>
                    <div class="max-h-96 overflow-auto">
                        <table v-if="students.length" class="w-full">
                            <tbody>
                                <tr v-for="s in students" :key="s.id" class="table-row">
                                    <td class="td"><p class="font-medium">{{ s.name }}</p><p class="text-xs text-faint">{{ s.email }}</p></td>
                                    <td class="td text-right"><button class="btn-ghost btn-sm" @click="removeStudent(s)"><Icon name="x" :size="14" /></button></td>
                                </tr>
                            </tbody>
                        </table>
                        <EmptyState v-else icon="users" title="No students enrolled" text="Upload a student sheet (Admin → Students) or enrol existing students on the right." />
                    </div>
                </section>
            </div>

            <div class="space-y-6">
                <section class="card p-5">
                    <h2 class="font-semibold">Enrol existing students</h2>
                    <p class="mt-1 text-xs text-muted">Students must already have accounts (Admin → Students upload). Paste emails, or upload a CSV with one email per row.</p>
                    <form @submit.prevent="addStudents">
                        <textarea v-model="enroll.emails" rows="5" class="input mt-4 font-mono text-xs" placeholder="alice@college.edu&#10;bob@college.edu"></textarea>
                        <label class="label mt-4">…or upload a CSV file</label>
                        <input ref="fileInput" type="file" accept=".csv,.txt" class="block w-full text-xs text-muted file:mr-3 file:rounded-lg file:border-0 file:bg-layer2 file:px-3 file:py-2 file:text-xs file:font-medium file:text-fg hover:file:bg-layer3"
                            @input="enroll.file = $event.target.files[0]" />
                        <p v-if="enroll.errors.emails || enroll.errors.file" class="field-error">{{ enroll.errors.emails || enroll.errors.file }}</p>
                        <button class="btn-primary mt-5 w-full" :disabled="enroll.processing || (!enroll.emails && !enroll.file)"><Icon name="users" :size="16" /> Enrol</button>
                    </form>
                </section>

                <section class="card p-5">
                    <h2 class="font-semibold">Topics</h2>
                    <ul class="mt-3 space-y-1">
                        <li v-for="t in topics" :key="t.id" class="flex items-center justify-between rounded-md px-2 py-1.5 text-sm hover:bg-layer2">
                            <span>{{ t.name }} <span class="text-xs text-faint">· {{ t.problems_count }}</span></span>
                            <button class="text-faint hover:text-danger" @click="delTopic(t)"><Icon name="trash" :size="14" /></button>
                        </li>
                        <li v-if="!topics.length" class="text-xs text-muted">No topics yet.</li>
                    </ul>
                    <form class="mt-3 flex gap-2" @submit.prevent="addTopic">
                        <input v-model="topic.name" class="input" placeholder="New topic" />
                        <button class="btn-secondary" :disabled="!topic.name || topic.processing">Add</button>
                    </form>
                    <p v-if="topic.errors.name" class="field-error">{{ topic.errors.name }}</p>
                </section>

                <section class="card p-5">
                    <h2 class="font-semibold">Settings</h2>
                    <form class="mt-4 space-y-3" @submit.prevent="saveSettings">
                        <div><label class="label">Code</label><input v-model="settings.code" class="input font-mono uppercase" required /><p v-if="settings.errors.code" class="field-error">{{ settings.errors.code }}</p></div>
                        <div><label class="label">Name</label><input v-model="settings.name" class="input" required /></div>
                        <div><label class="label">Description</label><textarea v-model="settings.description" rows="3" class="input"></textarea></div>
                        <label class="flex items-center gap-2 text-sm text-muted"><input v-model="settings.is_active" type="checkbox" class="rounded border-line" /> Active (visible to students)</label>
                        <button class="btn-primary w-full" :disabled="settings.processing">Save changes</button>
                    </form>
                    <button class="btn-danger mt-3 w-full" @click="deleteCourse"><Icon name="trash" :size="15" /> Delete course</button>
                </section>
            </div>
        </div>
    </AdminLayout>
</template>
