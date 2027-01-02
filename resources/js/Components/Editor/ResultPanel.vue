<script setup>
import { computed, ref, watch } from 'vue';
import Icon from '@/Components/Icon.vue';
import ProgressBar from '@/Components/ProgressBar.vue';
import { statusMeta, isPending } from '@/Composables/submission';

/**
 * Renders either a sample "Run" result  ({ results: [...], error })
 * or a full submission result ({ status, passed_count, total_count, ... }).
 */
const props = defineProps({ kind: String, run: Object, submission: Object });

const active = ref(0);
watch(() => props.run, () => (active.value = 0));

const cases = computed(() => props.run?.results ?? []);
const heading = computed(() => (cases.value.some((c) => c.passed === false || c.error) ? 'Some cases failed' : cases.value.every((c) => c.passed) ? 'All sample cases passed' : 'Finished'));
const meta = computed(() => (props.submission ? statusMeta(props.submission.status) : null));
</script>

<template>
    <!-- Sample run -->
    <div v-if="kind === 'run' && run">
        <div v-if="run.error" class="rounded-lg bg-danger/10 p-3">
            <p class="mb-1 text-sm font-semibold text-danger">{{ run.title || 'Error' }}</p>
            <pre class="whitespace-pre-wrap break-words font-mono text-[14px] text-danger/90">{{ run.error }}</pre>
        </div>
        <template v-else>
            <p class="mb-3 text-lg font-semibold" :class="heading === 'Some cases failed' ? 'text-danger' : 'text-ok'">
                {{ heading }}
                <span v-if="cases.some((c) => c.time)" class="ml-2 text-sm font-normal text-muted">
                    {{ Math.max(...cases.map((c) => c.time || 0)) }} ms
                </span>
            </p>
            <div class="mb-3 flex flex-wrap gap-2">
                <button v-for="(c, i) in cases" :key="i" type="button" class="pick inline-flex items-center gap-1.5"
                    :class="active === i && '!border-fg !text-fg'" @click="active = i">
                    <Icon v-if="c.passed != null || c.error" :name="c.passed ? 'check' : 'x'" :size="14" stroke="2.5" :class="c.passed ? 'text-ok' : 'text-danger'" />
                    Case {{ i + 1 }}<span v-if="c.passed != null" class="sr-only">{{ c.passed ? 'passed' : 'failed' }}</span>
                </button>
            </div>
            <div v-if="cases[active]" class="space-y-3">
                <div v-if="cases[active].error" class="rounded-lg bg-danger/10 p-3">
                    <pre class="whitespace-pre-wrap break-words font-mono text-[14px] text-danger">{{ cases[active].error }}</pre>
                </div>
                <div v-for="[label, val] in [['Input', cases[active].input], ['Output', cases[active].output], ['Expected', cases[active].expected]]" :key="label">
                    <template v-if="val != null && !(label === 'Output' && cases[active].error)">
                        <p class="mb-1 text-xs text-muted">{{ label }}</p>
                        <pre class="io">{{ val === '' ? '(empty)' : val }}</pre>
                    </template>
                </div>
            </div>
        </template>
    </div>

    <!-- Full submission -->
    <div v-else-if="kind === 'submit' && submission">
        <div v-if="isPending(submission.status)" class="flex items-center gap-3 py-6 text-info">
            <div class="w-full max-w-md">
                <div class="mb-4 flex gap-[3px]"><i v-for="n in 8" :key="n" class="cell-wait h-2 flex-1 rounded-[1px] bg-layer3" :style="{ animationDelay: `${n * 90}ms` }"></i></div>
                <p class="text-xl font-semibold">{{ meta.label }}</p>
                <p class="text-sm text-muted">Running your code against the hidden test cases.</p>
            </div>
        </div>
        <template v-else>
            <div class="enter flex flex-wrap items-baseline gap-x-4 gap-y-1">
                <p class="text-2xl font-semibold" :class="meta.cls">{{ meta.label }}</p>
                <p class="text-sm text-muted">
                    <template v-if="submission.total_count">{{ submission.passed_count }} of {{ submission.total_count }} test cases passed<template v-if="submission.runtime_ms != null">, </template></template>
                    <template v-if="submission.runtime_ms != null">{{ submission.runtime_ms }} ms</template>
                </p>
            </div>
            <ProgressBar v-if="submission.total_count" class="mt-3 max-w-md" verdict :value="submission.passed_count" :max="submission.total_count" :cells="40"
                :color="submission.status === 'right' ? 'bg-ok' : 'bg-fg/60'" />

            <div v-if="submission.error" class="mt-3 rounded-lg bg-danger/10 p-3">
                <pre class="max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[14px] text-danger">{{ submission.error }}</pre>
            </div>

            <div v-if="submission.status === 'wrong'" class="mt-3 space-y-3">
                <p v-if="submission.failed_index != null && !submission.errorneous_tc" class="text-sm text-muted">
                    Failed on hidden test case {{ submission.failed_index + 1 }}.
                </p>
                <template v-for="[label, val] in [['Input', submission.errorneous_tc], ['Expected', submission.expected_output], ['Your output', submission.actual_output]]" :key="label">
                    <div v-if="val != null && val !== ''">
                        <p class="mb-1 text-xs text-muted">{{ label }}</p>
                        <pre class="io max-h-40 overflow-auto">{{ val }}</pre>
                    </div>
                </template>
            </div>
        </template>
    </div>
</template>
