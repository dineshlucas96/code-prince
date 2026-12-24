import re
from urllib.parse import urlsplit

from sqlalchemy import select

from backend.models import User
from backend.services import mail


def signed_in(client):
    return client.get("/profile").status_code == 200


def test_pages_render(browser):
    client = browser()
    for url in ("/", "/login", "/forgot-password", "/reset-password/abc"):
        response = client.get(url)
        assert response.status_code == 200
        assert 'data-page="' in response.text and "window.__routes" in response.text


def test_login_redirects_and_logout(browser, make):
    user = make.user()
    client = browser()
    assert client.post("/login", {"email": user.email, "password": "password"}).headers["location"] == "/dashboard"
    assert signed_in(client)
    assert client.get("/login").headers["location"] == "/dashboard"
    assert client.post("/logout").headers["location"] == "/"
    assert not signed_in(client)


def test_wrong_password_and_throttle(browser, make):
    user = make.user()
    client = browser()
    client.post("/login", {"email": user.email, "password": "nope"})
    assert "do not match" in client.flash()["errors"]["email"]
    for _ in range(5):
        client.post("/login", {"email": user.email, "password": "nope"})
    client.post("/login", {"email": user.email, "password": "password"})
    assert "Too many login attempts" in client.flash()["errors"]["email"]
    assert not signed_in(client)


def test_guest_is_sent_to_login_and_back(browser, make):
    user = make.user()
    client = browser()
    assert client.get("/problems?search=x").headers["location"] == "/login"
    assert client.get("/problems", json_api=True).status_code == 401
    client.get("/profile")
    assert client.post("/login", {"email": user.email, "password": "password"}).headers["location"] == "/profile"


def test_csrf_is_required(browser, make):
    user = make.user()
    client = browser()
    client.get("/login")
    response = client.client.post("/login", json={"email": user.email, "password": "password"})
    assert response.status_code == 419


def test_laravel_password_hashes_still_work(browser, make, db):
    user = make.user()
    user.password = user.password.replace("$2b$", "$2y$")
    db.commit()
    browser().login(user)


def test_no_public_signup(browser):
    client = browser()
    assert client.get("/register").status_code == 404
    assert client.post("/register", {"email": "x@y.com"}).status_code == 404


def test_password_reset(browser, make):
    user = make.user()
    client = browser()
    client.post("/forgot-password", {"email": user.email})
    link = urlsplit(mail.outbox[-1]["url"])
    assert client.get(f"{link.path}?{link.query}").status_code == 200
    token = mail.outbox[-1]["token"]
    body = {"token": token, "email": user.email, "password": "new-password", "password_confirmation": "new-password"}
    assert client.post("/reset-password", {**body, "token": "wrong"}).status_code == 303
    assert "invalid" in client.flash()["errors"]["email"]
    assert client.post("/reset-password", body).headers["location"] == "/login"
    client.login(user, "new-password")
    client.post("/logout")
    client.post("/reset-password", body)  # single use
    assert "invalid" in client.flash()["errors"]["email"]


def test_password_change_signs_out_other_sessions(browser, make):
    user = make.user()
    here, elsewhere = browser().login(user), browser().login(user)
    body = {"current_password": "password", "password": "another-one", "password_confirmation": "another-one"}
    assert here.put("/password", {**body, "current_password": "bad"}).status_code == 303
    assert "incorrect" in here.flash()["errors"]["current_password"]
    here.put("/password", body)
    assert signed_in(here) and not signed_in(elsewhere)


def test_confirm_password_and_email_verification(browser, make, db):
    user = make.user()
    client = browser().login(user)
    client.post("/confirm-password", {"password": "bad"})
    assert "incorrect" in client.flash()["errors"]["password"]
    assert client.post("/confirm-password", {"password": "password"}).status_code == 303
    assert client.page("/verify-email")["component"] == "Auth/VerifyEmail"
    client.post("/email/verification-notification")
    link = urlsplit(mail.outbox[-1]["url"])
    assert client.get(f"{link.path}?expires=9999999999&signature=bad").status_code == 403
    assert client.get(f"{link.path}?{link.query}").headers["location"] == "/dashboard?verified=1"
    db.expire_all()
    assert db.scalar(select(User.email_verified_at).where(User.id == user.id))


def test_profile_update_and_delete(browser, make, db):
    user = make.user()
    user_id = user.id
    client = browser().login(user)
    response = client.patch("/profile", {"name": "Test User", "email": "test@example.com"})
    assert response.headers["location"] == "/profile"
    db.refresh(user)
    assert (user.name, user.email, user.email_verified_at) == ("Test User", "test@example.com", None)
    client.delete("/profile", {"password": "wrong-password"})
    assert "password" in client.flash()["errors"]
    assert client.delete("/profile", {"password": "password"}).headers["location"] == "/"
    db.expire_all()
    assert db.scalar(select(User).where(User.id == user_id)) is None
    assert not signed_in(client)
