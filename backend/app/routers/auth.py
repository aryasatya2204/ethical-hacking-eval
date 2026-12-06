import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import GoogleIn, LoginIn, RegisterIn, TokenOut, UserOut
from ..security import create_token, hash_password, verify_password

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_out(user: User) -> TokenOut:
    return TokenOut(access_token=create_token(user.id, user.role), user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email sudah terdaftar.")
    # role selalu 'user'; admin hanya dibuat lewat database (scripts/make_admin.py)
    user = User(name=body.name.strip(), email=email, password_hash=hash_password(body.password), role="user")
    db.add(user)
    db.commit()
    return _token_out(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Email atau kata sandi salah.")
    return _token_out(user)


@router.post("/google", response_model=TokenOut)
def google_login(body: GoogleIn, db: Session = Depends(get_db)):
    client_id = get_settings().google_client_id
    if not client_id:
        raise HTTPException(503, "Login Google belum dikonfigurasi.")
    try:
        from google.auth.transport import requests as grequests
        from google.oauth2 import id_token

        info = id_token.verify_oauth2_token(body.credential, grequests.Request(), client_id)
    except Exception:
        log.exception("Verifikasi token Google gagal")
        raise HTTPException(401, "Token Google tidak valid.")
    if not info.get("email_verified"):
        raise HTTPException(401, "Email Google belum terverifikasi.")

    email, gid = info["email"].lower(), info["sub"]
    user = db.scalar(select(User).where(User.google_id == gid)) or db.scalar(
        select(User).where(User.email == email)
    )
    if user:
        if not user.google_id:
            user.google_id = gid  # tautkan akun email/password yang sudah ada
            db.commit()
    else:
        user = User(name=info.get("name") or email.split("@")[0], email=email, google_id=gid, role="user")
        db.add(user)
        db.commit()
    return _token_out(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
