<script setup>
import { ref } from 'vue';
import { Head, Link, useForm } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import Modal from '@/Components/Modal.vue';
import EmptyState from '@/Components/EmptyState.vue';

defineProps({ courses: Array });

const show = ref(false);
const form = useForm({ code: '', name: '', description: '', is_active: true });
const submit = () => form.post(route('admin.courses.store'), { onSuccess: () => { show.value = false; form.reset(); } });
</script>

<template>
    <Head title="Courses" />
    <AdminLayout title="Courses" subtitle="Courses group topics, problems and enrolled students">
        <template #actions>
            <button class="btn-primary btn-sm" @click="show = true"><Icon name="plus" :size="15" /> New course</button>
        </template>

        <div v-if="courses.length" class="card overflow-hidden">
            <table class="w-full">
                <thead class="border-b border-line bg-layer2/40">
                    <tr><th class="th">Course</th><th class="th text-right">Topics</th><th class="th text-right">Problems</th><th class="th text-right">Students</th><th class="th">Status</th></tr>
                </thead>
                <tbody>
                    <tr v-for="c in courses" :key="c.id" class="table-row">
                        <td class="td">
                            <Link :href="route('admin.courses.show', c.id)" class="group flex items-center gap-3">
                                <span class="rounded-md bg-brand/10 px-2 py-0.5 font-mono text-xs font-semibold text-brand">{{ c.code }}</span>
                                <span class="font-medium group-hover:text-brand">{{ c.name }}</span>
                            </Link>
                        </td>
                        <td class="td text-right tabular-nums text-muted">{{ c.topics_count }}</td>
                        <td class="td text-right tabular-nums text-muted">{{ c.problems_count }}</td>
                        <td class="td text-right tabular-nums text-muted">{{ c.students_count }}</td>
                        <td class="td"><span class="chip" :class="c.is_active ? '!bg-ok/10 !text-ok' : ''">{{ c.is_active ? 'Active' : 'Archived' }}</span></td>
                    </tr>
                </tbody>
            </table>
        </div>
        <div v-else class="card">
            <EmptyState icon="book" title="No courses yet" text="Create your first course, then add topics, problems and students to it.">
                <button class="btn-primary" @click="show = true"><Icon name="plus" :size="16" /> New course</button>
            </EmptyState>
        </div>

        <Modal :show="show" max-width="lg" @close="show = false">
            <form class="p-6" @submit.prevent="submit">
                <h2 class="text-lg font-semibold">New course</h2>
                <div class="mt-5 space-y-4">
                    <div class="grid grid-cols-3 gap-3">
                        <div>
                            <label class="label">Code</label>
                            <input v-model="form.code" class="input font-mono uppercase" placeholder="CS101" required />
                            <p v-if="form.errors.code" class="field-error">{{ form.errors.code }}</p>
                        </div>
                        <div class="col-span-2">
                            <label class="label">Name</label>
                            <input v-model="form.name" class="input" placeholder="Introduction to Programming" required />
                            <p v-if="form.errors.name" class="field-error">{{ form.errors.name }}</p>
                        </div>
                    </div>
                    <div>
                        <label class="label">Description <span class="text-faint">(optional)</span></label>
                        <textarea v-model="form.description" rows="3" class="input"></textarea>
                    </div>
                </div>
                <div class="mt-6 flex justify-end gap-2">
                    <button type="button" class="btn-ghost" @click="show = false">Cancel</button>
                    <button class="btn-primary" :disabled="form.processing">Create course</button>
                </div>
            </form>
        </Modal>
    </AdminLayout>
</template>
