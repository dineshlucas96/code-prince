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
const label = (a) => [a.course, a.dept, a.year ? `Yr ${a.year}` : null, a.section ? `Sec ${a.section}` : null].filter(Boolean).join(' · ');
</script>

<template>
    <Head title="Faculty" />
    <AdminLayout title="Faculty" subtitle="Create faculty logins from an Excel sheet, or add them one by one">
        <template #actions><button class="btn-primary btn-sm" @click="openForm()"><Icon name="plus" :size="15" /> Add faculty</button></template>
        <ImportPanel title="Bulk create faculty" :post-url="route('admin.faculty.import')" :template-url="route('admin.faculty.template')"
            :columns="['Faculty Id', 'Name', 'Gmail Id', 'Mobile No', 'Course Handled', 'Dept', 'Year', 'Section']"
            help="One row per course/section a faculty member handles — repeat the Faculty Id for more rows. Re-uploading replaces that faculty member's assignments." />

        <div class="relative my-6 max-w-sm">
            <Icon name="search" :size="15" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
            <input v-model="f.search" class="input !pl-9" placeholder="Search faculty" />
        </div>

        <div class="card overflow-hidden">
            <table class="w-full">
                <thead><tr class="border-b border-line"><th class="th">Faculty Id</th><th class="th">Name</th><th class="th">Handles</th><th class="th text-center">Students</th><th class="th"></th></tr></thead>
                <tbody>
                    <tr v-for="x in faculty.data" :key="x.id" class="table-row">
                        <td class="td font-mono text-xs">{{ x.faculty_id }}</td>
                        <td class="td"><p class="font-medium">{{ x.name }}</p><p class="text-xs text-faint">{{ x.email }}<span v-if="x.phone"> · {{ x.phone }}</span></p></td>
                        <td class="td"><div class="flex flex-wrap gap-1">
                            <span v-for="(a, i) in x.assignments" :key="i" class="rounded-md bg-layer2 px-2 py-0.5 text-xs">{{ label(a) }}</span>
                        </div></td>
                        <td class="td text-center tabular-nums">{{ x.students }}</td>
                        <td class="td text-right"><button class="btn-secondary btn-sm" @click="openForm(x)">Edit</button></td>
                    </tr>
                    <tr v-if="!faculty.data.length"><td colspan="5" class="td py-10 text-center text-muted">No faculty yet. Upload a sheet above.</td></tr>
                </tbody>
            </table>
            <Pagination :meta="faculty" />
        </div>
        <FacultyFormModal :show="modal.show" :faculty="modal.faculty" :courses="courses" @close="modal.show = false" />
    </AdminLayout>
</template>
