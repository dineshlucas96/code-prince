<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import ace from 'ace-builds/src-noconflict/ace';
import 'ace-builds/src-noconflict/mode-python';
import 'ace-builds/src-noconflict/mode-java';
import 'ace-builds/src-noconflict/mode-c_cpp';
import 'ace-builds/src-noconflict/mode-javascript';
import 'ace-builds/src-noconflict/theme-tomorrow_night';
import 'ace-builds/src-noconflict/theme-chrome';
import 'ace-builds/src-noconflict/ext-language_tools';
import { useTheme } from '@/Composables/useTheme';

const props = defineProps({
    modelValue: { type: String, default: '' },
    mode: { type: String, default: 'python' },   // ace mode name
    fontSize: { type: Number, default: 14 },
    readOnly: Boolean,
});
const emit = defineEmits(['update:modelValue', 'run', 'submit']);

const el = ref(null);
let editor;

/** Used by the phone symbol keys. Goes through Ace's own typing path, so brackets still pair up. */
defineExpose({
    type: (text) => (text === '\t' ? editor.execCommand('indent') : editor.execCommand('insertstring', text)),
    undo: () => editor.undo(),
});
let silent = false;
const { theme } = useTheme();
const aceTheme = (t) => (t === 'dark' ? 'ace/theme/tomorrow_night' : 'ace/theme/chrome');

onMounted(() => {
    editor = ace.edit(el.value, {
        mode: `ace/mode/${props.mode}`,
        theme: aceTheme(theme.value),
        value: props.modelValue,
        fontSize: props.fontSize,
        fontFamily: '"Source Code Pro Variable", Menlo, Consolas, monospace',
        showPrintMargin: false,
        useWorker: false,          // no syntax-check workers; keeps the bundle simple
        tabSize: 4,
        useSoftTabs: true,
        wrap: false,
        readOnly: props.readOnly,
        enableBasicAutocompletion: true,
        enableLiveAutocompletion: false,
        scrollPastEnd: 0.2,
    });
    editor.renderer.setScrollMargin(8, 8);
    editor.on('change', () => {
        if (!silent) emit('update:modelValue', editor.getValue());
    });
    editor.commands.addCommand({ name: 'run', bindKey: { win: "Ctrl-'", mac: "Command-'" }, exec: () => emit('run') });
    editor.commands.addCommand({ name: 'submit', bindKey: { win: 'Ctrl-Enter', mac: 'Command-Enter' }, exec: () => emit('submit') });
});

watch(() => props.modelValue, (v) => {
    if (editor && v !== editor.getValue()) {
        silent = true;
        const pos = editor.getCursorPosition();
        editor.setValue(v, -1);
        editor.moveCursorToPosition(pos);
        silent = false;
    }
});
watch(() => props.mode, (m) => editor?.session.setMode(`ace/mode/${m}`));
watch(() => props.fontSize, (s) => editor?.setFontSize(s));
watch(theme, (t) => editor?.setTheme(aceTheme(t)));

// keep the editor sized correctly when the surrounding split pane moves
let ro;
onMounted(() => { ro = new ResizeObserver(() => editor?.resize()); ro.observe(el.value); });
onBeforeUnmount(() => { ro?.disconnect(); editor?.destroy(); });
</script>

<template>
    <div ref="el" class="h-full w-full"></div>
</template>
