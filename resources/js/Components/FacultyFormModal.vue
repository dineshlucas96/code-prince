<script setup>
import { ref, watch } from 'vue';
import { router, useForm } from '@inertiajs/vue3';
import axios from 'axios';
import { route } from '@/route';
import Modal from './Modal.vue';
import Icon from './Icon.vue';

const props = defineProps({ show: Boolean, faculty: Object, courses: Array });
const emit = defineEmits(['close']);

const blankRow = () => ({ course_id: props.courses[0]?.id ?? '', dept: '', year: '', section: '' });
const blank = () => ({ faculty_id: '', name: '', email: '', phone: '', dept: '', assignments: [blankRow()] });
const form = useForm(blank());
const loading = ref(false);

watch(() => [props.show, props.faculty?.id], async ([open]) => {
    if (!open) return;
    form.clearErrors();
    if (!props.faculty) { form.defaults(blank()).reset(); return; }
    loading.value = true;
    const { data } = await axios.get(route('admin.faculty.show', props.faculty.id));
    form.defaults({
        ...blank(), ...data, phone: data.phone ?? '', dept: data.dept ?? '',
        assignments: data.assignments.map((a) => ({ course_id: a.course_id, dept: a.dept ?? '', year: a.year ?? '', section: a.section ?? '' })),
    }).reset();
    loading.value = false;
});

const done = { preserveScroll: true, onSuccess: () => emit('close') };
const save = () => props.faculty ? form.put(route('admin.faculty.update', props.faculty.id), done) : form.post(route('admin.faculty.store'), done);
const reset = () => confirm(`Email ${props.faculty.name} a new temporary password?`) && router.post(route('admin.accounts.reset', props.faculty.id), {}, { preserveScroll: true, onSuccess: () => emit('close') });
const remove = () => confirm(`Remove ${props.faculty.name}? Their login and course assignments are deleted.`) && router.delete(route('admin.faculty.destroy', props.faculty.id), { preserveScroll: true, onSuccess: () => emit('close') });
</script>

<template>
    <Modal :show="show" max-width="2xl" @close="emit('close')">
        <form class="p-6" @submit.prevent="save">
            <h2 class="text-lg font-semibold">{{ faculty ? 'Edit faculty' : 'Add faculty' }}</h2>
            <p v-if="!faculty" class="mt-1 text-xs text-muted">A temporary password is generated and emailed to the faculty member.</p>
            <div v-if="loading" class="py-10 text-center text-muted"><Icon name="loader" class="mx-auto animate-spin" :size="20" /></div>
            <div v-else class="mt-5 grid gap-3 sm:grid-cols-2">
                <div><label class="label">Faculty Id *</label><input v-model="form.faculty_id" class="input font-mono" required /><p v-if="form.errors.faculty_id" class="field-error">{{ form.errors.faculty_id }}</p></div>
                <div><label class="label">Name *</label><input v-model="form.name" class="input" required /></div>
                <div class="sm:col-span-2"><label class="label">Gmail / college email *</label><input v-model="form.email" type="email" class="input" required /><p v-if="form.errors.email" class="field-error">{{ form.errors.email }}</p></div>
                <div><label class="label">Mobile</label><input v-model="form.phone" class="input" /></div>
                <div><label class="label">Dept</label><input v-model="form.dept" class="input" /></div>

                <div class="sm:col-span-2">
                    <div class="mb-1.5 flex items-center justify-between">
                        <label class="label !mb-0">Courses handled (course + dept / year / section; leave blank for all)</label>
                        <button type="button" class="btn-ghost btn-sm" @click="form.assignments.push(blankRow())"><Icon name="plus" :size="13" /> Add</button>
                    </div>
                    <div v-for="(a, i) in form.assignments" :key="i" class="mb-2 grid grid-cols-[1.4fr_1fr_.7fr_.7fr_auto] gap-2">
                        <select v-model="a.course_id" class="input"><option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }}</option></select>
                        <input v-model="a.dept" class="input" placeholder="Dept" />
                        <input v-model="a.year" type="number" min="1" max="10" class="input" placeholder="Year" />
                        <input v-model="a.section" class="input" placeholder="Sec" />
                        <button type="button" class="btn-ghost btn-sm" @click="form.assignments.splice(i, 1)"><Icon name="x" :size="14" /></button>
                    </div>
                    <p v-if="!courses.length" class="text-xs text-medium">Create a course first, then assign it here.</p>
                </div>
            </div>

            <div class="mt-6 flex flex-wrap items-center justify-between gap-2">
                <div v-if="faculty" class="flex gap-2">
                    <button type="button" class="btn-secondary btn-sm" @click="reset"><Icon name="refresh" :size="14" /> Reset password</button>
                    <button type="button" class="btn-danger btn-sm" @click="remove"><Icon name="trash" :size="14" /> Delete</button>
                </div>
                <span v-else></span>
                <div class="flex gap-2">
                    <button type="button" class="btn-ghost" @click="emit('close')">Cancel</button>
                    <button class="btn-primary" :disabled="form.processing || loading">{{ faculty ? 'Save changes' : 'Add faculty' }}</button>
                </div>
            </div>
        </form>
    </Modal>
</template>
