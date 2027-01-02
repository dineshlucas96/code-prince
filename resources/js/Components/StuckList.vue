<script setup>
import { Link } from '@inertiajs/vue3';
import { timeAgo } from '@/Composables/submission';

// students: [{ id, name, problem, fails, at, href, course? }]
defineProps({ students: Array });
</script>

<template>
    <ul class="sheet">
        <li v-for="s in students" :key="`${s.course}-${s.id}`" class="ruled">
            <Link :href="s.href" preserve-scroll class="group block px-3 py-3 transition-colors hover:bg-layer2/60">
                <span class="flex items-baseline justify-between gap-3"><span class="text-base font-semibold group-hover:text-brand">{{ s.name }}</span><span class="shrink-0 text-xs text-faint">{{ timeAgo(s.at) }}</span></span>
                <span class="block text-sm text-muted">Failed {{ s.problem }} {{ s.fails }} times<template v-if="s.course">, {{ s.course }}</template></span>
            </Link>
        </li>
        <li v-if="!students.length" class="px-3 py-4 text-muted">Nobody is stuck right now.</li>
    </ul>
</template>
