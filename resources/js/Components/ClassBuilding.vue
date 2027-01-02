<script setup>
import { computed } from 'vue';
import { STATES, count } from '@/Composables/activity';
import { timeAgo } from '@/Composables/submission';

/** One window per student. With `pickable`, each window is a button that reports the student it stands for. */
const props = defineProps({ people: Array, pickable: Boolean });
defineEmits(['pick']);
// Wider than tall, like the real one: 16 students make two floors of eight
const across = computed(() => Math.min(20, Math.max(5, Math.ceil(Math.sqrt(props.people.length * 4)))));
const describe = (p) => `${p.name}: ${p.state === "stuck" || p.state === "new" ? `${STATES[p.state].label.toLowerCase()}, ` : ""}${count(p.solved, 'problem')} solved${p.last ? `, last submitted ${timeAgo(p.last)}` : ''}`;
</script>

<template>
    <div>
        <div class="building">
            <div class="floors" :style="{ '--across': across, '--narrow': Math.min(people.length > 64 ? 12 : 8, across) }" :role="pickable ? undefined : 'img'" :aria-label="pickable ? undefined : `${count(people.length, 'student')}, one window each`">
                <component :is="pickable ? 'button' : 'span'" v-for="p in people" :key="p.id" :type="pickable ? 'button' : undefined" class="bay" :title="describe(p)"
                    :aria-label="pickable ? describe(p) : undefined" @click="pickable && $emit('pick', p)"><i class="pane" :class="STATES[p.state].pane"></i></component>
            </div>
        </div>
    </div>
</template>

<style scoped>
.building { overflow: hidden; border-top: 6px solid #f2c500; background: var(--scene-corridor); }
.floors { display: grid; grid-template-columns: repeat(var(--across), 1fr); padding-inline: 0.5rem;
    background: repeating-linear-gradient(transparent 0 2.9rem, var(--scene-lit-edge) 2.9rem 3.1rem, var(--scene-wall-a) 3.1rem 3.6rem); }
@media (max-width: 639px) { .floors { grid-template-columns: repeat(var(--narrow), 1fr); } }
.bay { display: flex; align-items: center; justify-content: center; height: 3.6rem; padding-bottom: 0.7rem; }
.bay .pane { width: min(2.1rem, 80%); height: 2.1rem; }
button.bay:hover .pane, button.bay:focus-visible .pane { outline: 2px solid rgb(var(--fg)); outline-offset: 2px; }
button.bay:focus-visible { outline: none; }
</style>
