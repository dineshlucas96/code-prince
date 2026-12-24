<?php

namespace App\Jobs;

use App\Models\Problem;
use App\Models\Submission;
use App\Services\Judge;
use Illuminate\Bus\Queueable;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Foundation\Bus\Dispatchable;
use Illuminate\Queue\InteractsWithQueue;
use Illuminate\Queue\SerializesModels;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/** Runs a submission against every test case (hidden ones included) and records the verdict. */
class SubmitAndCheckAllTestcasesJob implements ShouldQueue
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    public function __construct(
        private $code,
        private $problemId,
        private $languageId,
        private $submissionId,
    ) {}

    public int $tries = 1;
    public int $timeout = 120;

    /** A crash, timeout or killed worker must never leave a submission "processing" forever. */
    public function failed(\Throwable $e): void
    {
        Log::error('Judging job failed: ' . $e->getMessage());
        if ($s = Submission::find($this->submissionId)) {
            $this->finish($s, 'error', 'Judging was interrupted. Please submit again.');
        }
    }

    public function handle()
    {
        $submission = Submission::findOrFail($this->submissionId);
        $problem = Problem::findOrFail($this->problemId);
        $submission->update(['status' => 'processing']);

        $cases = $problem->testcases()->get(['testcase', 'expected_output']);
        if ($cases->isEmpty()) {
            return $this->finish($submission, 'error', error: 'This problem has no test cases yet.');
        }

        try {
            $results = $this->judge($problem, $cases->all());
        } catch (\Throwable $e) {
            Log::error('Judge0 failure: ' . $e->getMessage());
            return $this->finish($submission, 'error', error: 'The judge is currently unavailable. Please submit again shortly.');
        }

        $passed = 0;
        $status = 'right';
        $error = $failedInput = $expected = null;
        $runtime = 0;

        foreach ($cases as $i => $case) {
            $r = $results[$i] ?? ['status_id' => 13];
            $runtime = max($runtime, (int) round(((float) ($r['time'] ?? 0)) * 1000));
            $out = isset($r['stdout']) ? base64_decode($r['stdout']) : null;
            $sid = $r['status_id'] ?? 13;

            if ($sid === 3 && Judge::sameOutput($out, $case->expected_output)) {
                $passed++;
                continue;
            }
            if ($status !== 'right') continue;   // keep the first failure only

            $failedInput = $case->testcase;
            $expected = $case->expected_output;
            $status = match (true) {
                $sid === 3 => 'wrong',
                $sid === 5 => 'tle',
                default => 'error',
            };
            $error = match (true) {
                $sid === 3 => null,
                $sid === 5 => 'Time Limit Exceeded',
                $sid === 6 => base64_decode($r['compile_output'] ?? '') ?: 'Compilation error',
                default => base64_decode($r['stderr'] ?? '') ?: base64_decode($r['compile_output'] ?? '') ?: ($r['status']['description'] ?? 'Runtime error'),
            };
        }

        $this->finish($submission, $status, $error, $failedInput, $expected, $passed, $runtime);
    }

    private function judge(Problem $problem, array $cases): array
    {
        $payload = array_map(fn ($c) => [
            'source_code' => base64_encode($this->code),
            'language_id' => $this->languageId,
            'stdin' => base64_encode((string) $c->testcase),
            'cpu_time_limit' => $problem->time_limit_ms / 1000,
            'memory_limit' => Judge::memoryKb($problem, $this->languageId),
        ], $cases);

        $res = Judge::http()->post('/submissions/batch?base64_encoded=true', ['submissions' => $payload])->throw();
        $tokens = collect($res->json())->pluck('token')->implode(',');

        $deadline = microtime(true) + 90;
        do {
            usleep(400_000);
            $poll = Judge::http(15)->get('/submissions/batch', [
                'tokens' => $tokens,
                'base64_encoded' => 'true',
                'fields' => 'status_id,status,stdout,stderr,compile_output,time',
            ])->throw()->json('submissions') ?? [];
            $done = $poll && collect($poll)->every(fn ($r) => ($r['status_id'] ?? 1) > 2);
        } while (!$done && microtime(true) < $deadline);

        if (!$done) throw new \RuntimeException('Judge timed out');
        return $poll;
    }

    private function finish(Submission $s, string $status, ?string $error = null, ?string $input = null, ?string $expected = null, int $passed = 0, ?int $runtime = null)
    {
        $s->update([
            'status' => $status,
            'error' => $error,
            'errorneous_tc' => $input,
            'expected_output' => $expected,
            'passed_count' => $passed,
            'runtime_ms' => $runtime,
        ]);

        // explored_problems keeps one row per (student, problem), enforced by a unique index:
        // attempted -> solved (never back). Both writes are race-safe.
        if ($status === 'right') {
            DB::table('explored_problems')->upsert(
                [['user_id' => $s->user_id, 'problem_id' => $s->problem_id, 'status' => 'solved', 'created_at' => now(), 'updated_at' => now()]],
                ['user_id', 'problem_id'],
                ['status', 'updated_at'],
            );
        }
    }
}
