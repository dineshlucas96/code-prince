<script setup>
import { Link } from '@inertiajs/vue3';
import ApplicationLogo from '@/Components/ApplicationLogo.vue';
import ThemeToggle from '@/Components/ThemeToggle.vue';
import Icon from '@/Components/Icon.vue';

const points = [
    ['code', 'Solve in the browser', 'Python, Java, C++, C and JavaScript with instant feedback.'],
    ['flask', 'Judged against hidden tests', 'Every submission runs against the full test suite.'],
    ['book', 'Organised by course', 'Problems grouped by course and topic, set by your instructors.'],
];
</script>

<template>
    <div class="grid min-h-screen lg:grid-cols-2">
        <aside class="relative hidden overflow-hidden bg-brand text-white lg:flex lg:flex-col lg:justify-between lg:p-12">
            <Link href="/" class="[&_*]:!text-white [&_.text-gold]:!text-gold"><ApplicationLogo /></Link>
            <div class="relative">
                <span class="gold-rule mb-6"></span>
                <h2 class="max-w-md text-3xl font-semibold leading-tight tracking-tight">Practice programming the way your course teaches it.</h2>
                <ul class="mt-8 space-y-5">
                    <li v-for="[icon, title, text] in points" :key="title" class="flex gap-3">
                        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/10 text-white"><Icon :name="icon" /></span>
                        <span><span class="block font-medium">{{ title }}</span><span class="text-white/70">{{ text }}</span></span>
                    </li>
                </ul>
            </div>
            <p class="text-xs text-white/60">New Prince Shri Bhavani College of Engineering &amp; Technology</p>
        </aside>

        <section class="relative flex items-center justify-center px-6 py-12">
            <div class="absolute right-4 top-4"><ThemeToggle /></div>
            <div class="w-full max-w-sm">
                <Link href="/" class="mb-8 inline-block lg:hidden"><ApplicationLogo /></Link>
                <slot />
            </div>
        </section>
    </div>
</template>
