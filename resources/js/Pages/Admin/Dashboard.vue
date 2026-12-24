<script setup>
import { Head, Link } from '@inertiajs/vue3';
import { route } from '@/route';
import AdminLayout from '@/Layouts/AdminLayout.vue';
import Icon from '@/Components/Icon.vue';
import SolveCounts from '@/Components/SolveCounts.vue';
import { statusMeta, timeAgo } from '@/Composables/submission';

defineProps({ stats: Object, recent: Array, leaders: Array, courseProgress: Array });

const cards = [
    ['courses', 'Courses', 'book', 'admin.courses.index'],
    ['problems', 'Problems', 'code', 'admin.problems.index'],
    ['students', 'Students', 'users', 'admin.students.index'],
    ['faculty', 'Faculty', 'shield', 'admin.faculty.index'],
    ['submissions', 'Submissions', 'upload', null],
];
</script>

<template>
    <Head title="Admin" />
    <AdminLayout title="Overview" subtitle="Everything happening across your courses">
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <component :is="to ? Link : 'div'" v-for="[key, label, icon, to] in cards" :key="key" :href="to ? route(to) : undefined"
                class="card p-5 transition" :class="to && 'hover:border-brand/50'">
                <div class="flex items-center justify-between text-muted">
                    <span class="text-xs font-medium uppercase tracking-wide">{{ label }}</span>
                    <Icon :name="icon" :size="18" class="text-faint" />
                </div>
                <p class="mt-3 text-3xl font-bold tabular-nums">{{ stats[key].toLocaleString() }}</p>
            </component>
        </div>

        <div class="mt-4 flex items-center gap-2 text-xs text-muted" v-if="stats.pending">
            <Icon name="loader" :size="14" class="animate-spin text-info" /> {{ stats.pending }} submission(s) waiting to be judged
        </div>

        <div class="mt-8 grid gap-6 lg:grid-cols-2">
            <section class="card overflow-hidden">
                <header class="flex items-center justify-between border-b border-line px-5 py-3.5"><span class="font-semibold">Leaderboard</span>
                    <Link :href="route('admin.students.index')" class="text-xs text-brand hover:underline">All students</Link></header>
                <table class="w-full">
                    <thead><tr class="border-b border-line"><th class="th w-12">#</th><th class="th">Student</th><th class="th text-center">E</th><th class="th text-center">M</th><th class="th text-center">H</th><th class="th text-center">Total</th></tr></thead>
                    <tbody>
                        <tr v-for="r in leaders" :key="r.id" class="table-row">
                            <td class="td tabular-nums text-muted">{{ r.rank }}</td>
                            <td class="td"><p class="font-medium">{{ r.name }}</p><p class="text-xs text-faint">{{ r.reg_no }} · {{ [r.dept, r.year && 'Yr ' + r.year, r.section].filter(Boolean).join(' · ') }}</p></td>
                            <SolveCounts :row="r" />
                        </tr>
                        <tr v-if="!leaders.length"><td colspan="6" class="td py-10 text-center text-muted">No students yet.</td></tr>
                    </tbody>
                </table>
            </section>
            <section class="card overflow-hidden">
                <header class="border-b border-line px-5 py-3.5 font-semibold">Course progress</header>
                <table class="w-full">
                    <thead><tr class="border-b border-line"><th class="th">Course</th><th class="th text-center">Students</th><th class="th text-center">Active</th><th class="th text-center">Avg solved</th></tr></thead>
                    <tbody>
                        <tr v-for="c in courseProgress" :key="c.id" class="table-row">
                            <td class="td"><span class="mr-2 font-mono text-xs text-brand">{{ c.code }}</span>{{ c.name }}</td>
                            <td class="td text-center tabular-nums">{{ c.students }}</td>
                            <td class="td text-center tabular-nums">{{ c.active }}</td>
                            <td class="td text-center tabular-nums">{{ c.avg }} <span class="text-xs text-faint">/ {{ c.problems }}</span></td>
                        </tr>
                    </tbody>
                </table>
            </section>
        </div>

        <div class="mt-6 grid gap-6 lg:grid-cols-3">
            <section class="card overflow-hidden lg:col-span-2">
                <header class="border-b border-line px-5 py-3.5 font-semibold">Recent submissions</header>
                <table class="w-full">
                    <thead><tr class="border-b border-line"><th class="th">Student</th><th class="th">Problem</th><th class="th">Result</th><th class="th text-right">When</th></tr></thead>
                    <tbody>
                        <tr v-for="s in recent" :key="s.id" class="table-row">
                            <td class="td">{{ s.user?.name }}</td>
                            <td class="td text-muted">{{ s.problem?.name }}</td>
                            <td class="td font-medium" :class="statusMeta(s.status).cls">{{ statusMeta(s.status).label }}</td>
                            <td class="td text-right text-faint">{{ timeAgo(s.created_at) }}</td>
                        </tr>
                        <tr v-if="!recent.length"><td colspan="4" class="td py-10 text-center text-muted">No submissions yet.</td></tr>
                    </tbody>
                </table>
            </section>

            <section class="card p-5">
                <h2 class="font-semibold">Quick actions</h2>
                <div class="mt-4 space-y-2">
                    <Link :href="route('admin.courses.index')" class="btn-secondary w-full !justify-start"><Icon name="plus" :size="16" /> Create a course</Link>
                    <Link :href="route('admin.problems.create')" class="btn-secondary w-full !justify-start"><Icon name="code" :size="16" /> Add a problem</Link>
                    <a :href="route('admin.testcases.template')" class="btn-secondary w-full !justify-start"><Icon name="download" :size="16" /> Test case CSV template</a>
                </div>
            </section>
        </div>
    </AdminLayout>
</template>
