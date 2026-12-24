from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, logout, optional_user
from ..forms import Email, Form, FormError, payload, validate
from ..inertia import redirect, render
from ..models import Submission, User, explored_problems
from ..security import check_password

router = APIRouter()


class ProfileForm(Form):
    name: str = Field(max_length=255)
    email: Email = Field(max_length=255)


@router.get("/", name="home", dependencies=[Depends(optional_user)])
def home(request: Request):
    return render(request, "Welcome")


@router.get("/profile", name="profile.edit")
def edit(request: Request, user: User = Depends(current_user)):
    return render(request, "Profile/Edit", {
        "mustVerifyEmail": False, "status": request.state.session.get("flash", {}).get("status"),
        "avatarImage": user.avatar_image})


@router.patch("/profile", name="profile.update")
def update(request: Request, data: dict = Depends(payload), user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    form = validate(ProfileForm, data)
    if form.email != form.email.lower():
        raise FormError({"email": "The email field must be lowercase."})
    if db.scalar(select(User.id).where(User.email == form.email, User.id != user.id)):
        raise FormError({"email": "The email has already been taken."})
    if form.email != user.email:
        user.email_verified_at = None
    user.name, user.email = form.name, form.email
    db.commit()
    return redirect(request, "/profile")


@router.delete("/profile", name="profile.destroy")
def destroy(request: Request, data: dict = Depends(payload), user: User = Depends(current_user),
            db: Session = Depends(get_db)):
    password = str(data.get("password") or "")
    if not password:
        raise FormError({"password": "The password field is required."})
    if not check_password(password, user.password):
        raise FormError({"password": "The password is incorrect."})
    db.execute(delete(Submission).where(Submission.user_id == user.id))
    db.execute(delete(explored_problems).where(explored_problems.c.user_id == user.id))
    db.delete(user)
    db.commit()
    logout(request)
    return redirect(request, "/")
