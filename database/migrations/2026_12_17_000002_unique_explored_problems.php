<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/**
 * explored_problems should hold one row per (student, problem): attempted -> solved, never back.
 * The table had no key, so concurrent submits could insert duplicates. Collapse any existing duplicates
 * (keeping "solved" if any row says so, and the earliest created_at), then enforce it with a unique index.
 */
return new class extends Migration
{
    public function up(): void
    {
        $dupes = DB::table('explored_problems')
            ->select('user_id', 'problem_id')
            ->groupBy('user_id', 'problem_id')
            ->havingRaw('COUNT(*) > 1')
            ->get();

        foreach ($dupes as $d) {
            $rows = DB::table('explored_problems')->where('user_id', $d->user_id)->where('problem_id', $d->problem_id)->get();
            $keep = [
                'user_id' => $d->user_id,
                'problem_id' => $d->problem_id,
                'status' => $rows->contains('status', 'solved') ? 'solved' : 'attempted',
                'created_at' => $rows->pluck('created_at')->filter()->min(),
                'updated_at' => $rows->pluck('updated_at')->filter()->max(),
            ];
            DB::transaction(function () use ($d, $keep) {
                DB::table('explored_problems')->where('user_id', $d->user_id)->where('problem_id', $d->problem_id)->delete();
                DB::table('explored_problems')->insert($keep);
            });
        }

        Schema::table('explored_problems', function (Blueprint $table) {
            // the (user_id, problem_id) lookup index from the earlier migration is now redundant
            $table->dropIndex('explored_problems_user_problem_index');
            $table->unique(['user_id', 'problem_id'], 'explored_problems_user_problem_unique');
        });
    }

    public function down(): void
    {
        Schema::table('explored_problems', function (Blueprint $table) {
            $table->dropUnique('explored_problems_user_problem_unique');
            $table->index(['user_id', 'problem_id'], 'explored_problems_user_problem_index');
        });
    }
};
