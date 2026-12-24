<script setup>
import { reactive, watch } from 'vue';
import { Head, Link, router } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import DifficultyBadge from '@/Components/DifficultyBadge.vue';
import Pagination from '@/Components/Pagination.vue';
import EmptyState from '@/Components/EmptyState.vue';

const props = defineProps({ problems: Object, courses: Array, filters: Object });

const f = reactive({ search: props.filters.search ?? '', course: props.filters.course ?? '' });
let t;
const apply = () => router.get(route('admin.problems.index'), Object.fromEntries(Object.entries(f).filter(([, v]) => v)), { preserveState: true, replace: true });
watch(() => f.search, () => { clearTimeout(t); t = setTimeout(apply, 300); });
watch(() => f.course, apply);

const destroy = (p) => confirm(`Delete "${p.name}" together with all its test cases and submissions?`) && router.delete(route('admin.problems.destroy', p.id), { preserveScroll: true });
</script>

<template>
    <Head title="Problems" />
    <AdminLayout title="Problems" subtitle="Create problems and manage their test cases">
        <template #actions>
            <Link :href="route('admin.problems.create')" class="btn-primary btn-sm"><Icon name="plus" :size="15" /> New problem</Link>
        </template>

        <div class="mb-4 flex flex-wrap gap-2.5">
            <div class="relative min-w-[14rem] flex-1">
                <Icon name="search" :size="16" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
                <input v-model="f.search" type="search" class="input !pl-9" placeholder="Search problems" />
            </div>
            <select v-model="f.course" class="input !w-auto">
                <option value="">All courses</option>
                <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} — {{ c.name }}</option>
            </select>
        </div>

        <div class="card overflow-hidden">
            <table v-if="problems.data.length" class="w-full">
                <thead class="border-b border-line bg-layer2/40">
                    <tr><th class="th">Problem</th><th class="th">Course</th><th class="th">Difficulty</th><th class="th text-right">Test cases</th><th class="th">Visibility</th><th class="th"></th></tr>
                </thead>
                <tbody>
                    <tr v-for="p in problems.data" :key="p.id" class="table-row">
                        <td class="td"><Link :href="route('admin.problems.edit', p.id)" class="font-medium hover:text-brand">{{ p.name }}</Link></td>
                        <td class="td font-mono text-xs text-muted">{{ p.course?.code ?? '—' }}</td>
                        <td class="td"><DifficultyBadge :name="p.difficulty?.difficulty" /></td>
                        <td class="td text-right">
                            <Link :href="route('admin.problems.testcases', p.id)" class="tabular-nums hover:text-brand" :class="p.testcases_count ? 'text-muted' : 'font-medium text-danger'">
                                {{ p.testcases_count || 'None' }}
                            </Link>
                        </td>
                        <td class="td"><span class="chip" :class="p.is_published ? '!bg-ok/10 !text-ok' : ''">{{ p.is_published ? 'Published' : 'Draft' }}</span></td>
                        <td class="td">
                            <div class="flex justify-end gap-1">
                                <Link :href="route('admin.problems.edit', p.id)" class="btn-ghost btn-sm"><Icon name="edit" :size="14" /></Link>
                                <button class="btn-ghost btn-sm hover:!text-danger" @click="destroy(p)"><Icon name="trash" :size="14" /></button>
                            </div>
                        </td>
                    </tr>
                </tbody>
            </table>
            <EmptyState v-else icon="code" title="No problems found" text="Create a problem to get started.">
                <Link :href="route('admin.problems.create')" class="btn-primary"><Icon name="plus" :size="16" /> New problem</Link>
            </EmptyState>
            <Pagination :meta="problems" class="border-t border-line" />
        </div>
    </AdminLayout>
</template>
