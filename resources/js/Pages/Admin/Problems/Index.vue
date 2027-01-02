<script setup>
import { reactive, watch } from 'vue';
import { Head, Link, router } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';
import { ask } from '@/Composables/useConfirm';

const props = defineProps({ problems: Object, courses: Array, filters: Object });

const f = reactive({ search: props.filters.search ?? '', course: props.filters.course ?? '' });
let t;
const apply = () => router.get(route('admin.problems.index'), Object.fromEntries(Object.entries(f).filter(([, v]) => v)), { preserveState: true, replace: true });
watch(() => f.search, () => { clearTimeout(t); t = setTimeout(apply, 300); });
watch(() => f.course, apply);

const destroy = async (p) => (await ask({ title: `Delete ${p.name}?`, text: 'Its test cases and every submission to it are deleted too. This cannot be undone.', action: 'Delete problem', danger: true })) && router.delete(route('admin.problems.destroy', p.id), { preserveScroll: true });
</script>

<template>
    <Head title="Problems" />
    <AdminLayout title="Problems">
        <template #actions>
            <Link :href="route('admin.problems.create')" class="btn-primary btn-sm"><Icon name="plus" :size="15" /> New problem</Link>
        </template>

        <div class="mb-4 grid gap-2.5 sm:flex">
            <input v-model="f.search" type="search" class="input sm:!w-auto sm:min-w-[14rem] sm:flex-1" aria-label="Search problems" placeholder="Search by title" />
            <select v-model="f.course" aria-label="Course" class="input sm:!w-auto sm:max-w-72">
                <option value="">All courses</option>
                <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} {{ c.name }}</option>
            </select>
        </div>

        <div class="sheet stack">
            <table v-if="problems.data.length">
                <thead>
                    <tr><th class="th">Problem</th><th class="th">Course</th><th class="th">Difficulty</th><th class="th text-right">Test cases</th><th class="th pl-8">Status</th><th class="th"><span class="sr-only">Actions</span></th></tr>
                </thead>
                <tbody>
                    <tr v-for="p in problems.data" :key="p.id" class="ruled">
                        <td class="td cell-main"><Link :href="route('admin.problems.edit', p.id)" class="font-medium hover:text-brand">{{ p.name }}</Link></td>
                        <td class="td font-mono text-[14px] text-muted">{{ p.course?.code }}</td>
                        <td class="td"><DifficultyBadge :name="p.difficulty?.difficulty" /></td>
                        <td class="td text-right" data-l="Tests">
                            <Link :href="route('admin.problems.testcases', p.id)" class="tabular-nums hover:text-brand" :class="p.testcases_count ? 'text-muted' : 'font-medium text-danger'">
                                {{ p.testcases_count || 'None' }}
                            </Link>
                        </td>
                        <td class="td sm:pl-8"><span :class="p.is_published ? 'text-ok' : 'text-faint'">{{ p.is_published ? 'Published' : 'Draft' }}</span></td>
                        <td class="td cell-act">
                            <div class="flex justify-end">
                                <Link :href="route('admin.problems.edit', p.id)" class="btn-ghost btn-sm" :aria-label="`Edit ${p.name}`">Edit</Link>
                                <button type="button" class="btn-ghost btn-icon hover:!text-danger" :aria-label="`Delete ${p.name}`" @click="destroy(p)"><Icon name="trash" :size="16" /></button>
                            </div>
                        </td>
                    </tr>
                </tbody>
            </table>
            <EmptyState v-else title="No problems found" text="Change the search, or write a new problem.">
                <Link :href="route('admin.problems.create')" class="btn-primary"><Icon name="plus" :size="16" /> New problem</Link>
            </EmptyState>
        </div>
        <Pagination :meta="problems" />
    </AdminLayout>
</template>
