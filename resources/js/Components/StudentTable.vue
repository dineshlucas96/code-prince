<script setup>
import Pagination from './Pagination.vue';
import SolveCounts from './SolveCounts.vue';

defineProps({ students: Object, editable: Boolean, empty: { type: String, default: 'No students match these filters.' } });
defineEmits(['edit']);
</script>

<template>
    <div>
        <div class="sheet stack">
            <table>
                <thead>
                    <tr>
                        <th class="th w-14">Rank</th><th class="th">Reg no</th><th class="th">Name</th>
                        <th class="th">Dept</th><th class="th">Year</th><th class="th">Section</th>
                        <th class="th text-right">Easy</th><th class="th text-right">Medium</th><th class="th text-right">Hard</th><th class="th text-right">Total</th>
                        <th v-if="editable" class="th"><span class="sr-only">Actions</span></th>
                    </tr>
                </thead>
                <tbody>
                    <tr v-for="s in students.data" :key="s.id" class="ruled hover:bg-layer2/60">
                        <td class="td tabular-nums text-muted" data-l="Rank">{{ s.rank }}</td>
                        <td class="td font-mono text-[14px]">{{ s.reg_no }}</td>
                        <td class="td cell-main"><p class="font-medium">{{ s.name }}</p><p class="truncate text-xs text-faint">{{ s.email }}</p></td>
                        <td class="td text-muted">{{ s.dept }}</td>
                        <td class="td text-muted" data-l="Year">{{ s.year }}</td>
                        <td class="td text-muted" data-l="Section">{{ s.section }}</td>
                        <SolveCounts :row="s" />
                        <td v-if="editable" class="td cell-act text-right"><button type="button" class="btn-ghost btn-sm" :aria-label="`Edit ${s.name}`" @click="$emit('edit', s)">Edit</button></td>
                    </tr>
                    <tr v-if="!students.data.length"><td :colspan="editable ? 11 : 10" class="td py-8 text-muted">{{ empty }}</td></tr>
                </tbody>
            </table>
        </div>
        <Pagination :meta="students" />
    </div>
</template>
