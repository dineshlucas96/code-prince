<script setup>
import CampusScene from './CampusScene.vue';
defineProps({ title: String, text: String });
</script>

<template>
    <section class="sky relative h-52 overflow-hidden sm:h-48">
        <div class="relative z-10 mx-auto max-w-6xl px-4 pt-5 sm:px-6 sm:pt-7">
            <h1 class="page-title">{{ title }}</h1>
            <p class="mt-0.5 leading-snug">{{ text }}</p>
        </div>
        <CampusScene wide class="absolute bottom-0 left-[22%] h-[6.5rem] lg:left-[26%]" />
    </section>
</template>
