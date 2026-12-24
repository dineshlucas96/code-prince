<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Indexes for the columns the judge, the leaderboard and the reports filter on.
 * Plain (non-unique) indexes, so this cannot fail on existing duplicate rows.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('testcases', function (Blueprint $table) {
            $table->index('problem_id', 'testcases_problem_id_index');
        });

        Schema::table('explored_problems', function (Blueprint $table) {
            $table->index(['user_id', 'problem_id'], 'explored_problems_user_problem_index');
            $table->index(['problem_id', 'status'], 'explored_problems_problem_status_index');
        });

        Schema::table('submissions', function (Blueprint $table) {
            $table->index(['user_id', 'problem_id'], 'submissions_user_problem_index');
        });
    }

    public function down(): void
    {
        Schema::table('testcases', fn (Blueprint $t) => $t->dropIndex('testcases_problem_id_index'));
        Schema::table('explored_problems', function (Blueprint $t) {
            $t->dropIndex('explored_problems_user_problem_index');
            $t->dropIndex('explored_problems_problem_status_index');
        });
        Schema::table('submissions', fn (Blueprint $t) => $t->dropIndex('submissions_user_problem_index'));
    }
};
