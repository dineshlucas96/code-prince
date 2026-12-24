<script setup>
defineProps({ compact: Boolean });
</script>

<template>
    <span class="inline-flex items-center gap-2 font-semibold tracking-tight">
        <img src="/images/college-logo.jpg" alt="Code Prince" class="h-9 w-9 shrink-0 rounded-lg bg-white object-contain p-0.5" />
        <span v-if="!compact" class="text-base text-fg">Code <span class="text-gold">Prince</span></span>
    </span>
</template>
