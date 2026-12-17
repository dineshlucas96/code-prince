<?php

namespace App\Http\Controllers;

use App\Jobs\RunSamplesJob;
use App\Jobs\SubmitAndCheckAllTestcasesJob;
use Illuminate\Support\Facades\Cache;
use App\Models\Problem;
use App\Models\Submission;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;
use Illuminate\Validation\Rule;

class SubmissionController extends Controller
{
    /** Queue a run of the student's code on their own (sample / custom) inputs. Never touches hidden tests. */
    public function run(Request $request, Problem $problem)
    {
        $this->authorizeProblem($request, $problem);
        $data = $request->validate([
            'language_id' => ['required', Rule::in($this->languageIds())],
            'code' => 'required|string|max:' . config('judge.max_code_bytes'),
            'inputs' => 'required|array|min:1|max:5',
            'inputs.*' => 'nullable|string|max:10000',
        ]);

        $id = (string) \Illuminate\Support\Str::uuid();
        Cache::put(RunSamplesJob::key($id), ['status' => 'queued', 'user_id' => $request->user()->id, 'problem_id' => $problem->id], 600);
        RunSamplesJob::dispatch($id, $problem->id, (int) $data['language_id'], $data['code'], array_map('strval', $data['inputs']))
            ->onQueue(config('judge.queues.run'));

        return response()->json(['id' => $id, 'status' => 'queued'], 202);
    }

    /** Poll for the outcome of a run. */
    public function runStatus(Request $request, Problem $problem, string $runId)
    {
        $state = Cache::get(RunSamplesJob::key($runId));
        abort_unless($state && $state['user_id'] === $request->user()->id && $state['problem_id'] === $problem->id, 404);
        return response()->json(\Illuminate\Support\Arr::except($state, ['user_id', 'problem_id']));
    }

    /** Queue a full judging of the code against every test case. */
    public function submit(Request $request, Problem $problem)
    {
        $this->authorizeProblem($request, $problem);
        $data = $request->validate([
            'language_id' => ['required', Rule::in($this->languageIds())],
            'code' => 'required|string|max:' . config('judge.max_code_bytes'),
        ]);
        $user = $request->user();

        $submission = Submission::create([
            'user_id' => $user->id,
            'problem_id' => $problem->id,
            'language_id' => $data['language_id'],
            'code' => $data['code'],
            'status' => 'queued',
            'total_count' => $problem->testcases()->count(),
        ]);

        if (!$user->exploredProblems()->where('problems.id', $problem->id)->exists()) {
            $user->exploredProblems()->attach($problem->id, ['status' => 'attempted', 'created_at' => now(), 'updated_at' => now()]);
        }

        SubmitAndCheckAllTestcasesJob::dispatch($data['code'], $problem->id, (int) $data['language_id'], $submission->id)
            ->onQueue(config('judge.queues.submit'));

        return response()->json($this->present($submission, $problem), 202);
    }

    public function show(Request $request, Submission $submission)
    {
        abort_unless($submission->user_id === $request->user()->id || $request->user()->is_admin, 403);

        // Anything still pending after 5 minutes lost its worker (restart, crash): close it so the page stops waiting.
        if (in_array($submission->status, ['queued', 'processing'], true) && $submission->created_at->lt(now()->subMinutes(5))) {
            $submission->update(['status' => 'error', 'error' => 'Judging was interrupted. Please submit again.']);
        }
        return response()->json($this->present($submission, $submission->problem, withCode: true));
    }

    public function index(Request $request, Problem $problem)
    {
        $this->authorizeProblem($request, $problem);
        return response()->json(
            Submission::where('user_id', $request->user()->id)->where('problem_id', $problem->id)
                ->latest('id')->limit(50)
                ->get(['id', 'status', 'language_id', 'runtime_ms', 'passed_count', 'total_count', 'created_at'])
        );
    }

    /* ----------------------------------------------------------------- */

    private function present(Submission $s, Problem $problem, bool $withCode = false): array
    {
        // Only reveal failing test data when that test is a visible sample.
        $isSample = $s->errorneous_tc !== null
            && $problem->testcases()->where('is_trivial', true)->where('testcase', $s->errorneous_tc)->exists();

        return [
            'id' => $s->id,
            'status' => $s->status,
            'language_id' => $s->language_id,
            'passed_count' => $s->passed_count,
            'total_count' => $s->total_count,
            'runtime_ms' => $s->runtime_ms,
            'error' => $s->error,
            'errorneous_tc' => $isSample ? $s->errorneous_tc : null,
            'expected_output' => $isSample ? $s->expected_output : null,
            'created_at' => $s->created_at,
            'code' => $withCode ? $s->code : null,
        ];
    }

    private function sampleExpected(string $input, ?Problem $problem): ?string
    {
        return $problem?->testcases()->where('is_trivial', true)->where('testcase', $input)->value('expected_output');
    }

    private function authorizeProblem(Request $request, Problem $problem): void
    {
        abort_unless($request->user()->canAccessProblem($problem), 403, 'You are not enrolled in this course.');
    }

    private function languageIds(): array
    {
        return collect(config('judge.languages'))->pluck('id')->all();
    }

    private function judgeHeaders(): array
    {
        return array_filter(['X-Auth-Token' => config('judge.auth_token')]);
    }
}
