<script setup>
import { computed, ref } from 'vue';
import { Head } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import ImportPanel from '@/Components/ImportPanel.vue';
import FilterBar from '@/Components/FilterBar.vue';
import StudentTable from '@/Components/StudentTable.vue';
import StudentFormModal from '@/Components/StudentFormModal.vue';
import Icon from '@/Components/Icon.vue';
import { useFilters } from '@/Composables/useFilters';

const props = defineProps({ students: Object, summary: Object, filters: Object, options: Object, unknownFaculty: Boolean });

const { f, clear } = useFilters(() => route('admin.students.index'), props.filters, ['search', 'year', 'dept', 'section', 'course', 'faculty']);
const modal = ref({ show: false, student: null });
const openForm = (student = null) => (modal.value = { show: true, student });
const opt = (a) => a.map((v) => ({ value: v, label: v }));
const selects = computed(() => [
    { key: 'year', label: 'Year', options: opt(props.options.years) },
    { key: 'dept', label: 'Dept', options: opt(props.options.depts) },
    { key: 'section', label: 'Section', options: opt(props.options.sections) },
    { key: 'course', label: 'Course', options: props.options.courses.map((c) => ({ value: c.id, label: c.code })) },
    { key: 'faculty', label: 'Faculty', options: props.options.faculty.map((x) => ({ value: x.faculty_id, label: `${x.faculty_id} · ${x.name}` })) },
]);
</script>

<template>
    <Head title="Students" />
    <AdminLayout title="Students" subtitle="Progress and leaderboard across all students">
        <template #actions><button class="btn-primary btn-sm" @click="openForm()"><Icon name="plus" :size="15" /> Add student</button></template>
        <ImportPanel title="Bulk register students" :post-url="route('admin.students.import')" :template-url="route('admin.students.template')"
            :columns="['Reg No', 'Name', 'Year', 'Dept', 'Section', 'Gmail Id', 'Phone No', 'Courses', 'Faculty Ids']"
            help="Upload an Excel (.xlsx) or CSV sheet. Courses and Faculty Ids are comma-separated codes. Existing students (same reg no) are updated. Upload faculty first so Faculty Ids resolve." />

        <div class="my-6 grid gap-4 sm:grid-cols-3">
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Students</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.count }}</p></div>
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Solved ≥ 1 problem</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.active }}</p></div>
            <div class="card p-4"><p class="text-xs uppercase tracking-wide text-faint">Problems solved</p><p class="mt-1 text-2xl font-bold tabular-nums">{{ summary.solved }}</p></div>
        </div>

        <FilterBar :f="f" :selects="selects" @clear="clear" />
        <p v-if="unknownFaculty" class="mb-3 text-xs text-danger">No faculty with that id.</p>
        <StudentTable :students="students" editable @edit="openForm" />
        <StudentFormModal :show="modal.show" :student="modal.student" :courses="options.courses" :faculty="options.faculty" @close="modal.show = false" />
    </AdminLayout>
</template>
