import base64
from datetime import timedelta

import httpx
from conftest import xlsx
from sqlalchemy import func, select

from backend.db import now
from backend.models import Problem, Submission, Testcase, User, explored_problems
from backend.services import judge, mail


def by(db, **where):
    db.expire_all()
    return db.scalar(select(User).filter_by(**where))


def upload(client, url, name, content, **data):
    response = client.post(url, data, files={"file": (name, content)})
    assert response.status_code == 303, response.text
    return response


def test_admin_imports_faculty_then_students_from_xlsx(browser, make, db):
    admin = browser().login(make.user("admin"))
    course = make.course("CS101")
    upload(admin, "/admin/faculty/import", "f.xlsx", xlsx([
        ["Faculty id", "Name", "Gmail id", "Mobile no", "Course handled", "Dept", "Year", "Section"],
        ["F001", "Dr Ravi", "ravi@gmail.com", 9876500000, "CS101", "CSE", 2, "A"],
        ["F001", "Dr Ravi", "ravi@gmail.com", 9876500000, "CS101", "CSE", 2, "B"],
    ]))
    assert "1 faculty created" in admin.flash()["flash"]["success"]
    faculty = by(db, faculty_id="F001")
    assert faculty.role == "faculty" and len(faculty.assignments) == 2
    from backend.security import check_password
    assert check_password(mail.outbox[0]["password"], faculty.password)

    upload(admin, "/admin/students/import", "s.xlsx", xlsx([
        ["Reg. No", "Name", "Year", "Dept", "Section", "Gmail Id", "Phone No", "List of courses mapped",
         "List of faculties mapped"],
        ["21CS001", "Asha", 2, "CSE", "A", "asha@gmail.com", 9876543210, "CS101", "F001"],
        ["21CS002", "Bad", 2, "CSE", "A", "not-an-email", 1, "CS101", ""],
        ["21CS003", "Ghost", 2, "CSE", "B", "ghost@gmail.com", 1, "NOPE", ""],
    ]))
    errors = admin.flash()["flash"]["import_errors"]
    assert [e.split(":")[0] for e in errors] == ["Row 3", "Row 4"]
    assert admin.flash()["flash"]["import_errors"] is None  # flash is shown once
    student = by(db, reg_no="21CS001")
    assert (student.role, student.phone) == ("student", "9876543210")
    assert [c.id for c in student.courses] == [course.id]
    assert [f.id for f in student.mapped_faculty] == [faculty.id]
    assert by(db, reg_no="21CS002") is None
    assert by(db, reg_no="21CS003") is not None


def test_reupload_updates_without_resending_password(browser, make, db):
    admin = browser().login(make.user("admin"))
    for name in ("Old", "New"):
        upload(admin, "/admin/students/import", "s.xlsx",
               xlsx([["Reg No", "Name", "Gmail", "Year"], ["R1", name, "r1@gmail.com", "2nd"]]))
    assert db.scalar(select(func.count()).select_from(User).where(User.reg_no == "R1")) == 1
    user = by(db, reg_no="R1")
    assert (user.name, user.year) == ("New", 2)
    assert len(mail.outbox) == 1


def test_csv_import_with_bracketed_headers(browser, make, db):
    admin = browser().login(make.user("admin"))
    course = make.course("CS1010E")
    upload(admin, "/admin/faculty/import", "f.csv",
           b"Faculty Id,Name,Gmail Id,Mobile No,Course Handled (code),Dept,Year,Section\n"
           b"F001,Test Faculty,fac@gmail.com,9876500000,CS1010E,CSE,2,A\n")
    upload(admin, "/admin/students/import", "s.csv",
           b"Reg No,Name,Year,Dept,Section,Gmail Id,Phone No,Courses (codes),Faculty Ids\n"
           b"21CS001,Test Student,2,CSE,A,stu@gmail.com,9876543210,CS1010E,F001\n")
    assert [c.id for c in by(db, reg_no="21CS001").courses] == [course.id]
    assert len(by(db, faculty_id="F001").assignments) == 1


def test_bad_upload_is_reported(browser, make):
    admin = browser().login(make.user("admin"))
    upload(admin, "/admin/students/import", "s.xlsx", b"not a zip")
    assert "valid .xlsx" in admin.flash()["errors"]["file"]
    upload(admin, "/admin/students/import", "s.pdf", b"x")
    assert "type" in admin.flash()["errors"]["file"]


def test_only_admin_reaches_admin_pages(browser, make):
    for role in ("student", "faculty"):
        client = browser().login(make.user(role))
        assert client.get("/admin").status_code == 403
        assert client.get("/admin/students").status_code == 403
        assert client.post("/admin/students/import").status_code == 403
    admin = browser().login(make.user("admin"))
    for url in ("/admin", "/admin/students", "/admin/faculty", "/admin/courses", "/admin/problems",
                "/admin/problems/create", "/faculty", "/problems", "/profile"):
        assert admin.get(url).status_code == 200, url


def test_home_redirects_by_role(browser, make):
    assert browser().login(make.user("admin")).get("/dashboard").headers["location"] == "/admin"
    faculty = browser().login(make.user("faculty"))
    assert faculty.get("/dashboard").headers["location"] == "/faculty"
    assert faculty.get("/progress").status_code == 403
    assert browser().login(make.user()).get("/dashboard").status_code == 200


def test_faculty_scope_and_report(browser, make):
    mine, other = make.course("A1"), make.course("B1")
    faculty = make.user("faculty", faculty_id="F1")
    make.assign(faculty, mine, dept="CSE", year=2, section="A")
    in_scope = make.user(reg_no="S1", name="In Scope", dept="CSE", year=2, section="A")
    wrong = make.user(reg_no="S2", name="Wrong Section", dept="CSE", year=2, section="B")
    mapped = make.user(reg_no="S3", name="Mapped", dept="ECE", year=3, section="C")
    mine.students.extend([in_scope, wrong, mapped])
    faculty.mapped_students.append(mapped)
    make.db.commit()
    for difficulty in (1, 2, 3):
        problem = make.problem(mine, difficulty)
        make.solve(in_scope, problem)
        if difficulty == 1:
            make.solve(wrong, problem)

    client = browser().login(faculty)
    assert client.get(f"/faculty/courses/{other.id}").status_code == 403
    assert client.get(f"/faculty/courses/{other.id}/report").status_code == 403
    report = client.get(f"/faculty/courses/{mine.id}/report").text
    assert "Reg No,Student Name,Dept" in report
    assert "S1,In Scope,CSE,2,A,1,1,1,3" in report
    assert "S3,Mapped" in report and "Wrong Section" not in report
    home = client.page("/faculty")["props"]["courses"]
    assert home[0]["students"] == 2 and home[0]["classes"] == ["CSE Yr 2 Sec A"]
    props = client.page(f"/faculty/courses/{mine.id}?dept=CSE")["props"]
    assert len(props["activity"]["people"]) == 1 and props["students"]["total"] == 1


def test_progress_rank_within_course(browser, make):
    a, b, outsider = make.user(), make.user(), make.user()
    course = make.course("C1", students=[a, b])
    first, second = make.problem(course, 1), make.problem(course, 2)
    make.solve(b, first), make.solve(b, second), make.solve(a, first)
    props = browser().login(a).page("/progress")["props"]
    assert (props["board"]["rank"], props["board"]["size"], props["overall"]["total"]) == (2, 2, 1)
    assert browser().login(outsider).get("/progress").status_code == 200


def test_report_guards_against_csv_injection(browser, make):
    course = make.course("X")
    faculty = make.user("faculty")
    make.assign(faculty, course)
    course.students.append(make.user(name='=HYPERLINK("http://evil")', reg_no="Z1"))
    make.db.commit()
    assert "\"'=HYPERLINK" in browser().login(faculty).get(f"/faculty/courses/{course.id}/report").text


def test_admin_manages_people_by_hand(browser, make, db):
    admin_user = make.user("admin")
    admin = browser().login(admin_user)
    one, two = make.course("CS1"), make.course("CS2")

    admin.post("/admin/faculty", {"faculty_id": "F7", "name": "Dr Seven", "email": "f7@gmail.com",
                                  "assignments": [{"course_id": one.id, "dept": "CSE", "year": 2, "section": "A"}]})
    assert "errors" not in admin.flash() or not admin.flash()["errors"]
    faculty = by(db, faculty_id="F7")
    assert faculty.role == "faculty" and len(faculty.assignments) == 1
    assert mail.outbox[-1]["to"] == "f7@gmail.com"

    admin.post("/admin/students", {"reg_no": "R7", "name": "Stu", "email": "s7@gmail.com", "year": 2,
                                   "course_ids": [one.id], "faculty_ids": [faculty.id]})
    student = by(db, reg_no="R7")
    assert student.role == "student" and [c.id for c in student.courses] == [one.id]

    admin.post("/admin/students", {"reg_no": "R7", "name": "Dup", "email": "dup@gmail.com"})
    assert "reg_no" in admin.flash()["errors"]
    admin.post("/admin/students", {"reg_no": "R8", "name": "Dup", "email": "s7@gmail.com"})
    assert "email" in admin.flash()["errors"]

    old_hash = student.password
    admin.put(f"/admin/students/{student.id}",
              {"reg_no": "R7", "name": "Renamed", "email": "s7@gmail.com", "course_ids": [two.id], "faculty_ids": []})
    student = by(db, reg_no="R7")
    assert student.name == "Renamed" and student.password == old_hash and student.year == 2
    assert [c.id for c in student.courses] == [two.id]
    assert admin.get(f"/admin/students/{student.id}", json_api=True).json()["course_ids"] == [two.id]

    admin.put(f"/admin/faculty/{faculty.id}",
              {"faculty_id": "F7", "name": "Dr Seven", "email": "f7@gmail.com", "assignments": []})
    assert by(db, faculty_id="F7").assignments == []

    admin.post(f"/admin/accounts/{student.id}/reset-password")
    assert "emailed" in admin.flash()["flash"]["success"]
    assert by(db, reg_no="R7").password != old_hash

    assert admin.delete(f"/admin/students/{admin_user.id}").status_code == 404
    admin.delete(f"/admin/students/{student.id}")
    admin.delete(f"/admin/faculty/{faculty.id}")
    assert by(db, reg_no="R7") is None and by(db, faculty_id="F7") is None


def test_admin_courses_topics_and_problems(browser, make, db):
    admin = browser().login(make.user("admin"))
    response = admin.post("/admin/courses", {"code": "NEW1", "name": "New", "description": "", "is_active": True})
    course_url = response.headers["location"]
    course_id = int(course_url.rsplit("/", 1)[1])
    admin.post(f"{course_url}/topics", {"name": "Loops"})
    topic = admin.page(course_url)["props"]["topics"][0]

    student = make.user(email="one@uni.edu")
    admin.post(f"{course_url}/students", {"emails": "ONE@uni.edu, ghost@uni.edu", "file": None})
    assert "1 student(s) enrolled. Not registered yet: ghost@uni.edu" == admin.flash()["flash"]["success"]

    body = {"course_id": course_id, "name": "Adds", "difficulty_id": 1, "description": "<p>d</p>",
            "is_published": True, "time_limit_ms": 2000, "memory_limit_kb": 262144, "topic_ids": [topic["id"]],
            "examples": [{"input": "1", "output": "1", "explaination": ""}], "constraints": ["n > 0"],
            "hints": ["think"], "scaffolds": {"71": "print()", "999": "x"}}
    assert admin.post("/admin/problems", body).headers["location"].endswith("/testcases")
    problem = db.scalar(select(Problem).where(Problem.name == "Adds"))
    edit = admin.page(f"/admin/problems/{problem.id}/edit")["props"]["problem"]
    assert edit["scaffolds"] == {"71": "print()"} and edit["topic_ids"] == [topic["id"]]
    admin.put(f"/admin/problems/{problem.id}", {**body, "name": "Adds 2", "hints": []})
    assert admin.page(f"/admin/problems/{problem.id}/edit")["props"]["problem"]["hints"] == []

    editor = browser().login(student).page(f"/problems/{problem.id}")["props"]
    assert editor["problem"]["name"] == "Adds 2" and editor["problem"]["topics"][0]["name"] == "Loops"
    course_page = browser().login(student).page(f"/courses/{course_id}")["props"]
    assert course_page["topics"][0]["problems"][0]["difficulty"]["difficulty"] == "Easy"

    admin.delete(f"/admin/topics/{topic['id']}")
    admin.delete(f"/admin/problems/{problem.id}")
    admin.delete(course_url)
    assert admin.get(course_url).status_code == 404


def test_problem_creation_with_test_case_file(browser, make, db):
    admin = browser().login(make.user("admin"))
    course = make.course("P1")
    # what Inertia sends for a multipart form
    fields = {"course_id": str(course.id), "difficulty_id": "1", "description": "<p>d</p>", "is_published": "1",
              "time_limit_ms": "2000", "memory_limit_kb": "262144", "examples[0][input]": "1",
              "examples[0][output]": "1", "constraints[0]": "c", "scaffolds[71]": "print()"}
    good = b'input,expected_output,is_sample\n"3\n1 2 3",6,1\n"1\n5",5,0\n'
    response = admin.post("/admin/problems", {**fields, "name": "Adds"}, files={"testcases_file": ("t.csv", good)})
    problem = db.scalar(select(Problem).where(Problem.name == "Adds"))
    assert response.headers["location"] == f"/admin/problems/{problem.id}/testcases"
    cases = list(db.scalars(select(Testcase).where(Testcase.problem_id == problem.id)))
    assert len(cases) == 2 and sum(c.is_trivial for c in cases) == 1

    admin.post("/admin/problems", {**fields, "name": "Broken"}, files={"testcases_file": ("t.csv", b"a,b\n1,2\n")})
    assert "testcases_file" in admin.flash()["errors"]
    assert db.scalar(select(Problem).where(Problem.name == "Broken")) is None


def test_test_case_import_export(browser, make, db):
    admin = browser().login(make.user("admin"))
    problem = make.problem(make.course("A1"))
    url = f"/admin/problems/{problem.id}/testcases"
    upload(admin, url, "tc.csv", b'input,expected_output,is_sample\n"3\n1 2 3",6,1\n"2\n-5 -5",-10,0\n', mode="replace")
    exported = admin.get(f"{url}.csv").content
    assert b",-10,0" in exported
    upload(admin, url, "tc.csv", exported, mode="replace")
    rows = list(db.scalars(select(Testcase).order_by(Testcase.id)))
    assert [r.testcase for r in rows] == ["3\n1 2 3", "2\n-5 -5"] and rows[1].expected_output == "-10"
    upload(admin, url, "tc.csv", b"input,expected_output\n1,\n", mode="replace")
    assert "file" in admin.flash()["errors"]
    assert admin.page(url)["props"]["totals"] == {"all": 2, "samples": 1}
    assert admin.get("/admin/testcases/template").status_code == 200
    admin.delete(f"{url}/{rows[0].id}")
    assert admin.page(url)["props"]["totals"]["all"] == 1


def test_student_only_sees_enrolled_course_problems(browser, make):
    student = make.user()
    mine, other = make.course("A1", students=[student]), make.course("B1")
    ok, hidden, draft = make.problem(mine), make.problem(other), make.problem(mine, published=False)
    client = browser().login(student)
    assert client.get(f"/problems/{ok.id}").status_code == 200
    assert client.get(f"/problems/{hidden.id}").status_code == 403
    assert client.get(f"/problems/{draft.id}").status_code == 403
    assert client.get("/problems/abc").status_code == 404
    assert client.get(f"/courses/{other.id}").status_code == 403
    assert client.get(f"/courses/{mine.id}").status_code == 200
    assert [p["id"] for p in client.page("/problems")["props"]["problems"]["data"]] == [ok.id]


def test_stuck_submissions_are_closed_when_polled(browser, make):
    user = make.user()
    problem = make.problem(make.course("S1", students=[user]))
    values = dict(user_id=user.id, problem_id=problem.id, language_id=71, code="x", status="processing")
    fresh = make.save(Submission(**values))
    stuck = make.save(Submission(**values, created_at=now() - timedelta(minutes=6)))
    client = browser().login(user)
    assert client.get(f"/submissions/{fresh.id}", json_api=True).json()["status"] == "processing"
    assert client.get(f"/submissions/{stuck.id}", json_api=True).json()["status"] == "error"
    assert browser().login(make.user()).get(f"/submissions/{fresh.id}", json_api=True).status_code == 403


def fake_judge(*outputs, status_id=3, seen=None):
    """outputs: the stdout Judge0 reports for each submitted program."""
    def handle(request):
        if seen is not None:
            seen.append(request)
        if request.method == "POST":
            return httpx.Response(201, json=[{"token": f"t{i}"} for i in range(len(outputs))])
        return httpx.Response(200, json={"submissions": [
            {"status_id": status_id, "stdout": base64.b64encode(o.encode()).decode(), "time": "0.012"}
            for o in outputs]})
    judge.transport = httpx.MockTransport(handle)


def test_run_is_queued_polled_and_private(browser, make):
    a, b = make.user(), make.user()
    problem = make.problem(make.course("R1", students=[a, b]))
    make.case(problem)
    fake_judge("6\n")
    client = browser().login(a)
    response = client.post(f"/problems/{problem.id}/run", {"language_id": 71, "code": "print(6)", "inputs": ["3"]},
                           json_api=True)
    assert response.status_code == 202
    url = f"/problems/{problem.id}/run/{response.json()['id']}"
    done = client.get(url, json_api=True).json()
    assert done["status"] == "done" and done["results"][0]["passed"] and "user_id" not in done
    assert browser().login(b).get(url, json_api=True).status_code == 404
    bad = client.post(f"/problems/{problem.id}/run", {"language_id": 1, "code": "", "inputs": []}, json_api=True)
    assert bad.status_code == 422 and {"language_id", "code", "inputs"} <= set(bad.json()["errors"])


def test_run_reports_a_friendly_error_when_the_judge_is_down(browser, make):
    user = make.user()
    problem = make.problem(make.course("R2", students=[user]))
    judge.transport = httpx.MockTransport(lambda request: httpx.Response(503))
    client = browser().login(user)
    run_id = client.post(f"/problems/{problem.id}/run", {"language_id": 71, "code": "x", "inputs": ["1"]},
                         json_api=True).json()["id"]
    state = client.get(f"/problems/{problem.id}/run/{run_id}", json_api=True).json()
    assert state["status"] == "error" and "busy or unavailable" in state["message"]


def test_submit_judges_hidden_cases_and_records_progress(browser, make, db):
    user = make.user()
    problem = make.problem(make.course("J1", students=[user]))
    make.case(problem, "1", "1", sample=True)
    make.case(problem, "2", "2", sample=False)
    client = browser().login(user)
    url = f"/problems/{problem.id}/submit"
    body = {"language_id": 62, "code": "x"}

    def status():
        db.expire_all()
        return db.scalar(select(explored_problems.c.status))

    seen = []
    fake_judge("1\n", "wrong", seen=seen)
    first = client.post(url, body, json_api=True).json()
    result = client.get(f"/submissions/{first['id']}", json_api=True).json()
    assert (result["status"], result["passed_count"], result["total_count"]) == ("wrong", 1, 2)
    assert result["errorneous_tc"] is None and result["expected_output"] is None  # hidden case stays hidden
    assert b'"memory_limit":2000000' in seen[0].content.replace(b" ", b"")  # Java floor
    assert status() == "attempted"

    fake_judge("1", "2  \r\n")
    second = client.post(url, body, json_api=True).json()
    accepted = client.get(f"/submissions/{second['id']}", json_api=True).json()
    assert (accepted["status"], accepted["runtime_ms"], status()) == ("right", 12, "solved")

    fake_judge("nope", "2")
    third = client.post(url, body, json_api=True).json()
    failed = client.get(f"/submissions/{third['id']}", json_api=True).json()
    assert failed["errorneous_tc"] == "1" and failed["expected_output"] == "1"  # sample may be shown
    assert status() == "solved"  # never goes back
    history = client.get(f"/problems/{problem.id}/submissions", json_api=True).json()
    assert [h["status"] for h in history] == ["wrong", "right", "wrong"]


def test_submit_rate_limit(browser, make):
    user = make.user()
    problem = make.problem(make.course("L1", students=[user]))
    client = browser().login(user)
    codes = [client.post(f"/problems/{problem.id}/submit", {"language_id": 71, "code": "x"}, json_api=True).status_code
             for _ in range(11)]
    assert codes == [202] * 10 + [429]


def test_inertia_protocol(browser, make):
    client = browser().login(make.user())
    response = client.get("/dashboard", inertia=True)
    assert response.headers["x-inertia"] == "true" and response.json()["component"] == "Dashboard"
    stale = client.get("/dashboard", inertia=True, headers={"X-Inertia-Version": "old"})
    assert stale.status_code == (409 if response.json()["version"] != "dev" else 200)
    partial = client.get("/dashboard", inertia=True, headers={
        "X-Inertia-Partial-Data": "courses", "X-Inertia-Partial-Component": "Dashboard"}).json()
    assert set(partial["props"]) == {"courses", "errors"}
