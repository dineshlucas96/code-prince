"""The class picture for faculty and the "what next" parts of the student pages."""
from datetime import timedelta

from backend.db import now
from backend.models import Submission


def submit(make, user, problem, status="wrong", days=0, runtime=10):
    return make.save(Submission(user_id=user.id, problem_id=problem.id, code="x", language_id=71, status=status,
                                passed_count=0, total_count=1, runtime_ms=runtime, created_at=now() - timedelta(days=days)))


def test_class_states_and_stuck_students(browser, make):
    busy, stuck, quiet, new, unlucky = (make.user(name=n, dept="CSE", reg_no=n) for n in ("Busy", "Stuck", "Quiet", "New", "Unlucky"))
    course = make.course(students=[busy, stuck, quiet, new, unlucky])
    one, two = make.problem(course), make.problem(course)
    make.solve(busy, one); submit(make, busy, one, "right")
    for _ in range(3):
        submit(make, stuck, two)
        submit(make, unlucky, two, "error", runtime=None)     # judge outage: must not count against the student
        submit(make, busy, one)                               # failed first, solved since
    for _ in range(4):
        submit(make, quiet, two, days=30)                     # old struggle

    faculty = make.user("faculty"); make.assign(faculty, course)
    props = browser().login(faculty).page(f"/faculty/courses/{course.id}")["props"]["activity"]
    assert {p["name"]: p["state"] for p in props["people"]} == {
        "Busy": "active", "Stuck": "stuck", "Quiet": "quiet", "New": "new", "Unlucky": "active"}
    assert [(s["name"], s["problem"], s["fails"]) for s in props["stuck"]] == [("Stuck", two.name, 3)]
    assert props["counts"] == {"active": 2, "stuck": 1, "quiet": 1, "new": 1} and props["worked"] == 3
    assert [(p["tried"], p["solved"]) for p in props["problems"]] == [(1, 1), (3, 0)]

    searched = browser().login(faculty).page(f"/faculty/courses/{course.id}?search=Stuck")["props"]
    assert searched["students"]["total"] == 1 and len(searched["activity"]["people"]) == 5

    home = browser().login(faculty).page("/faculty")["props"]["courses"][0]
    assert home["students"] == 5 and home["counts"]["stuck"] == 1


def test_faculty_only_see_their_own_class(browser, make):
    mine, other = make.user(dept="CSE"), make.user(dept="IT")
    course = make.course(students=[mine, other]); problem = make.problem(course)
    for _ in range(3):
        submit(make, other, problem)
    faculty = make.user("faculty"); make.assign(faculty, course, dept="CSE")
    home = browser().login(faculty).page("/faculty")["props"]["courses"][0]
    assert [p["id"] for p in home["people"]] == [mine.id] and home["stuck"] == []


def test_next_problem_prefers_started_and_skips_unjudgeable(browser, make, db):
    student = make.user(); course = make.course(students=[student])
    done, empty, fresh, started = (make.problem(course) for _ in range(4))
    for p in (done, fresh, started):
        make.case(p)
    make.solve(student, done)
    page = lambda: browser().login(student).page("/dashboard")["props"]["courses"][0]
    assert page()["next"] == {"id": fresh.id, "name": fresh.name, "started": False}
    from backend.models import explored_problems
    db.execute(explored_problems.insert().values(user_id=student.id, problem_id=started.id, status="attempted")); db.commit()
    assert page()["next"] == {"id": started.id, "name": started.name, "started": True}


def test_problem_list_status_tabs(browser, make):
    student, mate = make.user(), make.user(); course = make.course(students=[student, mate])
    a, b = make.problem(course), make.problem(course, difficulty=2)
    make.solve(student, a); make.solve(mate, a)
    client = browser().login(student)
    props = client.page("/problems?status=todo")["props"]
    assert [p["id"] for p in props["problems"]["data"]] == [b.id] and props["counts"] == {"solved": 1, "tried": 0, "todo": 1}
    assert client.page("/problems?difficulty=2")["props"]["counts"] == {"solved": 0, "tried": 0, "todo": 1}
    assert client.page("/problems?status=solved")["props"]["problems"]["data"][0]["solved_by"] == 2
    assert client.page("/problems?status=nonsense")["props"]["problems"]["total"] == 2
