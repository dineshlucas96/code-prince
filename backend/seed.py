"""
Demo data (all passwords: password):
  admin@uni.edu   faculty@uni.edu (F001)   student@uni.edu (21CS001) + 5 more students
Problems read from stdin and write to stdout (the judge compares stdout).
"""
from datetime import timedelta

from sqlalchemy import insert, select

from .db import SessionLocal, now
from .models import (Constraint, Course, CourseFaculty, Difficulty, Example, Problem, Scaffold, Submission, Testcase,
                     Topic, User, explored_problems, related_topics)
from .security import hash_password


def seed_difficulties(db) -> None:
    for ident, name in ((1, "Easy"), (2, "Medium"), (3, "Hard")):
        if not db.get(Difficulty, ident):
            db.add(Difficulty(id=ident, difficulty=name))
    db.commit()


def seed_demo() -> None:
    with SessionLocal() as db:
        seed_difficulties(db)
        if db.scalar(select(User.id).where(User.email == "admin@uni.edu")):
            print("Demo data already present.")
            return
        password = hash_password("password")

        def person(role, name, email, **extra):
            user = User(name=name, email=email, password=password, **extra)
            user.set_role(role)
            db.add(user)
            return user

        person("admin", "Admin", "admin@uni.edu")
        faculty = person("faculty", "Dr. Ravi", "faculty@uni.edu", faculty_id="F001", dept="CSE")
        students = []
        for i, name in enumerate(["Student", "Asha Kumar", "Bala Singh", "Chitra Iyer", "Dev Patel", "Esha Rao"]):
            email = "student@uni.edu" if i == 0 else name.split()[0].lower() + "@uni.edu"
            students.append(person("student", name, email, reg_no=f"21CS{i + 1:03d}", dept="CSE", year=2,
                                   section="A" if i < 3 else "B", phone=f"98765432{i:02d}"))

        course = Course(code="CS101", name="Introduction to Programming",
                        description="Fundamentals of programming: input/output, loops, arrays and strings.")
        course.students.extend(students)
        db.add(course)
        db.flush()
        faculty.assignments.append(CourseFaculty(course_id=course.id, dept="CSE", year=2))
        arrays, maths = Topic(name="Arrays", course_id=course.id), Topic(name="Math", course_id=course.id)
        db.add_all([arrays, maths])
        db.flush()

        problems = [
            _problem(db, course, maths, 1, "Sum of Numbers",
                     "<p>You are given an integer <code>n</code> followed by <code>n</code> integers. Print their sum.</p>"
                     "<p><b>Input:</b> first line <code>n</code>, second line <code>n</code> space-separated integers.</p>"
                     "<p><b>Output:</b> a single integer.</p>",
                     [("3\n1 2 3", "6", "1 + 2 + 3 = 6"), ("2\n-5 5", "0", None)],
                     ["1 <= n <= 10^5", "-10^9 <= a[i] <= 10^9"],
                     [("3\n1 2 3", "6", True), ("2\n5 5", "10", True), ("1\n-7", "-7", False),
                      ("5\n" + " ".join(["1000000000"] * 5), "5000000000", False), ("4\n10 20 30 40", "100", False)],
                     {
                         71: "n = int(input())\nnums = list(map(int, input().split()))\n# print the sum\n",
                         54: "#include <iostream>\nusing namespace std;\n\nint main() {\n    int n;\n    cin >> n;\n    // read n numbers and print their sum\n    return 0;\n}\n",
                         62: "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        int n = sc.nextInt();\n        // read n numbers and print their sum\n    }\n}\n",
                         50: "#include <stdio.h>\n\nint main() {\n    int n;\n    scanf(\"%d\", &n);\n    /* read n numbers and print their sum */\n    return 0;\n}\n",
                         63: "const lines = require('fs').readFileSync(0, 'utf8').split('\\n');\nconst n = parseInt(lines[0]);\n// print the sum\n",
                     }),
            _problem(db, course, arrays, 2, "Maximum Element",
                     "<p>Given <code>n</code> integers, print the largest one.</p><p><b>Input:</b> first line <code>n</code>, "
                     "second line <code>n</code> integers.</p><p><b>Output:</b> the maximum value.</p>",
                     [("4\n3 9 2 7", "9", None)], ["1 <= n <= 10^5"],
                     [("4\n3 9 2 7", "9", True), ("1\n-3", "-3", True), ("3\n-1 -2 -3", "-1", False)],
                     {71: "n = int(input())\nnums = list(map(int, input().split()))\n"}),
        ]

        # Some activity so dashboards, heat map and leaderboard have data.
        for i, user in enumerate(students):
            for j, (problem, total) in enumerate(problems[:max(0, 2 - i // 2)]):
                when = now() - timedelta(days=i * 3 + j * 5)
                db.execute(insert(explored_problems).values(user_id=user.id, problem_id=problem.id, status="solved",
                                                            created_at=when, updated_at=when))
                db.add(Submission(user_id=user.id, problem_id=problem.id, language_id=71, status="right",
                                  code="# demo", passed_count=total, total_count=total, created_at=when,
                                  updated_at=when))
        db.commit()
        print("Demo data created (all passwords: password).")


def _problem(db, course, topic, difficulty, name, description, examples, constraints, cases, scaffolds):
    p = Problem(name=name, description=description, course_id=course.id, tc_parameters="", difficulty_id=difficulty)
    db.add(p)
    db.flush()
    db.execute(insert(related_topics).values(problem_id=p.id, topic_id=topic.id))
    db.add_all(Example(problem_id=p.id, input=i, output=o, explaination=why) for i, o, why in examples)
    db.add_all(Constraint(problem_id=p.id, constraint=c) for c in constraints)
    db.add_all(Testcase(problem_id=p.id, testcase=i, expected_output=o, is_trivial=s) for i, o, s in cases)
    db.add_all(Scaffold(problem_id=p.id, language_id=lang, scaffholding=code) for lang, code in scaffolds.items())
    return p, len(cases)
