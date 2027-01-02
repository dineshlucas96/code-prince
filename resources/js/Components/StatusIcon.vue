<script setup>
import Icon from './Icon.vue';
defineProps({ status: String });
</script>

<template>
    <span class="inline-flex w-5 items-center align-middle justify-center">
        <template v-if="status === 'solved'"><Icon name="check" :size="17" stroke="2.5" class="text-ok" /><span class="sr-only">Solved</span></template>
        <template v-else-if="status === 'attempted'"><span class="h-2.5 w-2.5 rounded-full border-2 border-medium" title="Attempted"></span><span class="sr-only">Attempted</span></template>
        <span v-else class="sr-only">Not started</span>
    </span>
</template>
