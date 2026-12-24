<script setup>
import { Head, Link, usePage } from '@inertiajs/vue3';
import { route } from 'ziggy-js';
import ApplicationLogo from '@/Components/ApplicationLogo.vue';
import ThemeToggle from '@/Components/ThemeToggle.vue';
import Icon from '@/Components/Icon.vue';

const user = usePage().props.auth.user;

const features = [
    ['book', 'Course-based problem sets', 'Instructors publish problems per course and topic. You only see what you are enrolled in.'],
    ['terminal', 'A real coding workspace', 'Write code in a full editor, run it on sample tests and submit against the hidden suite.'],
    ['flask', 'Instant, fair judging', 'Every submission is queued and executed in an isolated sandbox with time and memory limits.'],
    ['history', 'Track your progress', 'See solved problems, attempts and your full submission history for every problem.'],
];
</script>

<template>
    <Head title="Welcome" />
    <div class="relative min-h-screen overflow-hidden">
        <!-- campus photo, washed out so the text stays calm and readable -->
        <div class="pointer-events-none absolute inset-x-0 top-0 h-[44rem] bg-cover bg-center" style="background-image: url('/images/campus.jpg')"></div>
        <div class="pointer-events-none absolute inset-x-0 top-0 h-[44rem] bg-app/80 backdrop-blur-[2px]"></div>
        <div class="pointer-events-none absolute inset-x-0 top-[28rem] h-64 bg-gradient-to-b from-transparent to-app"></div>

        <header class="relative mx-auto flex h-20 max-w-6xl items-center justify-between px-6">
            <ApplicationLogo />
            <div class="flex items-center gap-2">
                <ThemeToggle />
                <Link :href="user ? route('dashboard') : route('login')" class="btn-primary">{{ user ? 'Open dashboard' : 'Log in' }}</Link>
            </div>
        </header>

        <section class="relative mx-auto max-w-6xl px-6 pb-24 pt-20 text-center sm:pt-28">
            <span class="gold-rule mx-auto mb-6"></span>
            <p class="text-xs font-medium uppercase tracking-[0.2em] text-muted">New Prince Shri Bhavani College of Engineering &amp; Technology</p>
            <h1 class="mx-auto mt-6 max-w-3xl text-4xl font-semibold tracking-tight sm:text-6xl">
                Practice code. <span class="text-brand">Pass your course.</span>
            </h1>
            <p class="mx-auto mt-6 max-w-xl text-base text-muted sm:text-lg">
                Problems set by your instructors, judged instantly, organised by course.
            </p>
            <div class="mt-9 flex justify-center">
                <Link :href="user ? route('dashboard') : route('login')" class="btn-primary !px-7 !py-3 text-base">{{ user ? 'Open dashboard' : 'Log in' }}</Link>
            </div>

            <div class="mx-auto mt-20 max-w-2xl overflow-hidden rounded-xl border border-line bg-layer1 text-left shadow-pop">
                <div class="flex items-center justify-between border-b border-line px-4 py-2.5 text-xs text-faint">
                    <span>Sum of Numbers</span><span>Python 3</span>
                </div>
                <pre class="overflow-x-auto p-5 font-mono text-[13px] leading-6"><span class="text-faint">1</span>  n = int(input())
<span class="text-faint">2</span>  nums = list(map(int, input().split()))
<span class="text-faint">3</span>  print(sum(nums))</pre>
                <div class="flex items-center gap-2 border-t border-line px-5 py-3 text-sm text-ok">
                    <Icon name="check" :size="16" stroke="2.5" /> <span class="font-medium">Accepted</span>
                    <span class="text-faint">· 5 / 5 test cases passed</span>
                </div>
            </div>
        </section>

        <section class="relative mx-auto grid max-w-6xl gap-x-10 gap-y-8 border-t border-line px-6 pb-24 pt-14 sm:grid-cols-2 lg:grid-cols-4">
            <div v-for="([, title, text], i) in features" :key="title">
                <span class="text-xs font-medium text-gold">0{{ i + 1 }}</span>
                <h3 class="mt-2 font-semibold">{{ title }}</h3>
                <p class="mt-1.5 text-muted">{{ text }}</p>
            </div>
        </section>
    </div>
</template>
