import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_token

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(401, "Belum login.")
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Sesi tidak valid atau sudah berakhir. Silakan login ulang.")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "Akun tidak ditemukan.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    # Role dibaca dari database (bukan dari token) agar perubahan role langsung berlaku.
    if user.role != "admin":
        raise HTTPException(403, "Hanya admin yang boleh mengakses halaman ini.")
    return user
