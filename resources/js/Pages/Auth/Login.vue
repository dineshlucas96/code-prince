<script setup>
import Checkbox from '@/Components/Checkbox.vue';
import GuestLayout from '@/Layouts/GuestLayout.vue';
import InputError from '@/Components/InputError.vue';
import InputLabel from '@/Components/InputLabel.vue';
import TextInput from '@/Components/TextInput.vue';
import { Head, Link, useForm } from '@inertiajs/vue3';
import { route } from '@/route';

defineProps({
    canResetPassword: Boolean,
    status: String,
});

const form = useForm({ email: '', password: '', remember: false });

const submit = () => {
    form.post(route('login'), { onFinish: () => form.reset('password') });
};
</script>

<template>
    <GuestLayout>
        <Head title="Log in" />

        <h1 class="text-2xl font-bold tracking-tight">Welcome back</h1>
        <p class="mt-1 text-muted">Log in to continue practising.</p>

        <div v-if="status" class="mt-4 rounded-lg bg-ok/10 px-3 py-2 text-sm text-ok">{{ status }}</div>

        <form class="mt-8 space-y-4" @submit.prevent="submit">
            <div>
                <InputLabel for="email" value="Email" />
                <TextInput id="email" type="email" v-model="form.email" required autofocus autocomplete="username" placeholder="you@university.edu" />
                <InputError :message="form.errors.email" />
            </div>
            <div>
                <div class="flex items-center justify-between">
                    <InputLabel for="password" value="Password" />
                    <Link v-if="canResetPassword" :href="route('password.request')" class="mb-1.5 text-xs text-brand hover:underline">Forgot password?</Link>
                </div>
                <TextInput id="password" type="password" v-model="form.password" required autocomplete="current-password" />
                <InputError :message="form.errors.password" />
            </div>
            <label class="flex items-center gap-2 text-muted">
                <Checkbox name="remember" v-model:checked="form.remember" /> Remember me
            </label>
            <button class="btn-primary w-full !py-2.5" :disabled="form.processing">Log in</button>
        </form>

        <p class="mt-6 text-center text-xs text-faint">Accounts are created by your administrator. Check your college email for your login details.</p>
    </GuestLayout>
</template>
