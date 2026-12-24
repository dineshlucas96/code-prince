"""Login, logout, password reset / change / confirm and email verification. There is no public signup."""
import hashlib
import hmac
import secrets
import time
from datetime import timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from .. import config
from ..cache import cache
from ..db import get_db, now
from ..deps import current_user, guest, login, logout, optional_user, throttle
from ..forms import Email, Form, FormError, payload, validate
from ..inertia import back, redirect, render
from ..models import User, password_reset_tokens
from ..security import check_password, fingerprint, hash_password, temporary_password
from ..services import mail

router = APIRouter()
RESET_EXPIRY = timedelta(minutes=60)


class LoginForm(Form):
    email: Email
    password: str
    remember: bool = False


class EmailForm(Form):
    email: Email


class ResetForm(Form):
    token: str
    email: Email
    password: str = Field(min_length=8)
    password_confirmation: str


class PasswordForm(Form):
    current_password: str
    password: str = Field(min_length=8)
    password_confirmation: str | None = None


def confirmed(password: str, confirmation: str | None) -> None:
    if password != confirmation:
        raise FormError({"password": "The password field confirmation does not match."})


@router.get("/login", name="login", dependencies=[Depends(guest)])
def login_page(request: Request):
    status = request.state.session.get("flash", {}).get("status")
    return render(request, "Auth/Login", {"canResetPassword": True, "status": status})


@router.post("/login", name="login.store", dependencies=[Depends(guest)])
def login_submit(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    form = validate(LoginForm, data)
    key = f"login:{form.email.lower()}|{request.client.host if request.client else ''}"
    state = cache.get(key) or {"count": 0, "until": 0}
    if state["count"] >= 5 and state["until"] > time.time():
        seconds = int(state["until"] - time.time()) + 1
        raise FormError({"email": f"Too many login attempts. Please try again in {seconds} seconds."})

    user = db.scalar(select(User).where(User.email == form.email))
    if not user or not check_password(form.password, user.password):
        if state["until"] <= time.time():
            state = {"count": 0, "until": time.time() + 60}
        state["count"] += 1
        cache.put(key, state, 60)
        raise FormError({"email": "These credentials do not match our records."})

    cache.forget(key)
    intended = request.state.session.pop("intended", None)
    login(request, user, form.remember)
    return redirect(request, intended or "/dashboard")


@router.post("/logout", name="logout", dependencies=[Depends(current_user)])
def logout_submit(request: Request):
    logout(request)
    return redirect(request, "/")


@router.get("/forgot-password", name="password.request", dependencies=[Depends(guest)])
def forgot_page(request: Request):
    status = request.state.session.get("flash", {}).get("status")
    return render(request, "Auth/ForgotPassword", {"status": status})


@router.post("/forgot-password", name="password.email", dependencies=[Depends(guest)])
def forgot_submit(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    form = validate(EmailForm, data)
    throttle(f"reset:{request.client.host if request.client else ''}", 6)
    user = db.scalar(select(User).where(User.email == form.email))
    if not user:
        raise FormError({"email": "We can't find a user with that email address."})

    created = db.scalar(select(password_reset_tokens.c.created_at).where(password_reset_tokens.c.email == user.email))
    if created and now() - created < timedelta(seconds=60):
        raise FormError({"email": "Please wait before retrying."})

    token = secrets.token_hex(32)
    db.execute(delete(password_reset_tokens).where(password_reset_tokens.c.email == user.email))
    db.execute(insert(password_reset_tokens).values(email=user.email, token=hash_password(token), created_at=now()))
    db.commit()
    url = f"{config.APP_URL}/reset-password/{token}?{urlencode({'email': user.email})}"
    mail.send_link(user.email, "Reset Password Notification",
                   "You asked to reset your password. This link expires in 60 minutes.", "Reset password", url,
                   token=token)
    return back(request, status="We have emailed your password reset link.")


@router.get("/reset-password/{token}", name="password.reset", dependencies=[Depends(guest)])
def reset_page(request: Request, token: str, email: str = ""):
    return render(request, "Auth/ResetPassword", {"email": email, "token": token})


@router.post("/reset-password", name="password.store", dependencies=[Depends(guest)])
def reset_submit(request: Request, data: dict = Depends(payload), db: Session = Depends(get_db)):
    form = validate(ResetForm, data)
    confirmed(form.password, form.password_confirmation)
    throttle(f"reset:{request.client.host if request.client else ''}", 6)
    user = db.scalar(select(User).where(User.email == form.email))
    row = user and db.execute(select(password_reset_tokens).where(password_reset_tokens.c.email == user.email)).first()
    if not row or now() - row.created_at > RESET_EXPIRY or not check_password(form.token, row.token):
        raise FormError({"email": "This password reset token is invalid."})

    user.password = hash_password(form.password)
    user.remember_token = temporary_password(60)
    db.execute(delete(password_reset_tokens).where(password_reset_tokens.c.email == user.email))
    db.commit()
    return redirect(request, "/login", status="Your password has been reset.")


@router.put("/password", name="password.update")
def password_update(request: Request, data: dict = Depends(payload), user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    form = validate(PasswordForm, data)
    if not check_password(form.current_password, user.password):
        raise FormError({"current_password": "The password is incorrect."})
    confirmed(form.password, form.password_confirmation)
    user.password = hash_password(form.password)
    db.commit()
    request.state.session["auth"] = fingerprint(user.password)  # stay signed in here, sign out elsewhere
    return back(request)


@router.get("/confirm-password", name="password.confirm", dependencies=[Depends(current_user)])
def confirm_page(request: Request):
    return render(request, "Auth/ConfirmPassword")


@router.post("/confirm-password", name="password.confirm.store")
def confirm_submit(request: Request, data: dict = Depends(payload), user: User = Depends(current_user)):
    if not check_password(str(data.get("password") or ""), user.password):
        raise FormError({"password": "The provided password is incorrect."})
    request.state.session["password_confirmed_at"] = int(time.time())
    return redirect(request, request.state.session.pop("intended", None) or "/dashboard")


def _signature(user: User, expires: int) -> str:
    return fingerprint(f"verify:{user.id}:{hashlib.sha1(user.email.encode()).hexdigest()}:{expires}")


@router.get("/verify-email", name="verification.notice")
def verify_notice(request: Request, user: User = Depends(current_user)):
    if user.email_verified_at:
        return redirect(request, "/dashboard")
    return render(request, "Auth/VerifyEmail", {"status": request.state.session.get("flash", {}).get("status")})


@router.get("/verify-email/{ident}/{email_hash}", name="verification.verify")
def verify(request: Request, ident: int, email_hash: str, expires: int = 0, signature: str = "",
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    valid = (ident == user.id and expires > time.time()
             and hmac.compare_digest(email_hash.encode(), hashlib.sha1(user.email.encode()).hexdigest().encode())
             and hmac.compare_digest(signature.encode(), _signature(user, expires).encode()))
    if not valid:
        raise HTTPException(403, "Invalid or expired verification link.")
    if not user.email_verified_at:
        user.email_verified_at = now()
        db.commit()
    return redirect(request, "/dashboard?verified=1")


@router.post("/email/verification-notification", name="verification.send")
def send_verification(request: Request, user: User = Depends(current_user)):
    if user.email_verified_at:
        return redirect(request, "/dashboard")
    throttle(f"verify:{user.id}", 6)
    expires = int(time.time()) + 3600
    url = (f"{config.APP_URL}/verify-email/{user.id}/{hashlib.sha1(user.email.encode()).hexdigest()}"
           f"?expires={expires}&signature={_signature(user, expires)}")
    mail.send_link(user.email, "Verify Email Address", "Please verify your email address.", "Verify email", url)
    return back(request, status="verification-link-sent")
