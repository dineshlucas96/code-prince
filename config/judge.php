<?php

return [
    // Judge0 base URL, e.g. http://localhost:2358 (no trailing slash)
    'url' => env('JUDGE0_URL', 'http://' . env('JUDGE0_DOMAIN', 'localhost:2358')),
    'auth_token' => env('JUDGE0_AUTH_TOKEN'),

    // Queue names. Both default to 'default', so existing deployments and local dev (`php artisan queue:work`)
    // behave exactly as before. Production sets them so a burst of Run never waits behind Submit (and vice versa);
    // workers then start with `--queue=submit,run,default`.
    'queues' => [
        'run' => env('JUDGE_QUEUE_RUN', 'default'),
        'submit' => env('JUDGE_QUEUE_SUBMIT', 'default'),
    ],

    // Public id => Judge0 language id
    'languages' => [
        ['id' => 71, 'key' => 'python',     'name' => 'Python 3',   'ace' => 'python'],
        ['id' => 62, 'key' => 'java',       'name' => 'Java',       'ace' => 'java',       'min_memory_kb' => 2000000],
        ['id' => 54, 'key' => 'cpp',        'name' => 'C++',        'ace' => 'c_cpp'],
        ['id' => 50, 'key' => 'c',          'name' => 'C',          'ace' => 'c_cpp'],
        ['id' => 63, 'key' => 'javascript', 'name' => 'JavaScript', 'ace' => 'javascript', 'min_memory_kb' => 1048576],
    ],

    // 'min_memory_kb': JVM / V8 reserve a lot of address space, and without cgroups (Docker Desktop)
    // Judge0 enforces memory per process, so these runtimes need a higher floor than the problem's limit.

    // Submissions
    'max_code_bytes' => 65535,
    'submissions_per_minute' => 10,     // per user
    'run_per_minute' => 30,             // per user (sample run)
];
