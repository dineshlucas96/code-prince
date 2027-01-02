<script setup>
import CampusScene from './CampusScene.vue';
defineProps({ title: String, text: String });
</script>

<template>
    <section class="sky relative h-[15.5rem] overflow-hidden sm:h-[17rem]">
        <div class="relative z-10 mx-auto max-w-6xl px-4 pt-6 sm:px-6 sm:pt-8">
            <h1 class="page-title">{{ title }}</h1>
            <p class="mt-1 max-w-[46ch] leading-snug opacity-90 sm:text-lg"><slot>{{ text }}</slot></p>
        </div>
        <CampusScene wide class="absolute bottom-0 left-[22%] h-32 sm:h-[9.5rem] lg:left-[24%]" />
    </section>
</template>
