<script setup>
import { ref } from 'vue';
import { Head } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import ImportPanel from '@/Components/ImportPanel.vue';
import Pagination from '@/Components/Pagination.vue';
import Icon from '@/Components/Icon.vue';
import FacultyFormModal from '@/Components/FacultyFormModal.vue';
import { useFilters } from '@/Composables/useFilters';

const props = defineProps({ faculty: Object, filters: Object, courses: Array });
const modal = ref({ show: false, faculty: null });
const openForm = (faculty = null) => (modal.value = { show: true, faculty });
const { f } = useFilters(() => route('admin.faculty.index'), props.filters, ['search']);
const label = (a) => [a.course, a.dept, a.year ? `Yr ${a.year}` : null, a.section ? `Sec ${a.section}` : null].filter(Boolean).join(' ');
</script>

<template>
    <Head title="Faculty" />
    <AdminLayout title="Faculty">
        <template #actions><button class="btn-primary btn-sm" @click="openForm()"><Icon name="plus" :size="15" /> Add faculty</button></template>
        <ImportPanel title="Import from a spreadsheet" :post-url="route('admin.faculty.import')" :template-url="route('admin.faculty.template')"
            :columns="['Faculty Id', 'Name', 'Gmail Id', 'Mobile No', 'Course Handled', 'Dept', 'Year', 'Section']"
            help="Use one row for each class a faculty member teaches, repeating their Faculty Id. Importing again replaces their earlier assignments. New faculty are emailed a temporary password." />

        <input v-model="f.search" type="search" class="input mb-5 mt-10 !block max-w-sm" aria-label="Search faculty" placeholder="Search by name, ID or email" />

        <div class="sheet stack">
            <table>
                <thead><tr><th class="th">Faculty ID</th><th class="th">Name</th><th class="th">Teaches</th><th class="th text-right">Students</th><th class="th"><span class="sr-only">Actions</span></th></tr></thead>
                <tbody>
                    <tr v-for="x in faculty.data" :key="x.id" class="ruled">
                        <td class="td font-mono text-[14px]">{{ x.faculty_id }}</td>
                        <td class="td cell-main"><p class="font-medium">{{ x.name }}</p><p class="text-xs text-faint">{{ x.email }}<span v-if="x.phone">, {{ x.phone }}</span></p></td>
                        <td class="td"><p v-for="(a, i) in x.assignments" :key="i" class="text-sm text-muted">{{ label(a) }}</p></td>
                        <td class="td text-right tabular-nums" data-l="Students">{{ x.students }}</td>
                        <td class="td cell-act text-right"><button type="button" class="btn-ghost btn-sm" :aria-label="`Edit ${x.name}`" @click="openForm(x)">Edit</button></td>
                    </tr>
                    <tr v-if="!faculty.data.length"><td colspan="5" class="td py-8 text-muted">No faculty found.</td></tr>
                </tbody>
            </table>
        </div>
        <Pagination :meta="faculty" />
        <FacultyFormModal :show="modal.show" :faculty="modal.faculty" :courses="courses" @close="modal.show = false" />
    </AdminLayout>
</template>
