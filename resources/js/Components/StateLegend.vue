<script setup>
import { STATES } from '@/Composables/activity';
defineProps({ counts: Object });
</script>

<template>
    <ul class="flex flex-wrap gap-x-6 gap-y-2 text-sm">
        <li v-for="(s, key) in STATES" :key="key" class="flex items-center gap-2" :class="!counts[key] && 'opacity-50'">
            <i class="pane !h-5 !w-4" :class="s.pane"></i><span><b class="font-semibold tabular-nums">{{ counts[key] }}</b> {{ s.label.toLowerCase() }}</span>
        </li>
    </ul>
</template>
