import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import desc, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .analyzer import analyze_url
from .config import CORS_ORIGINS
from .database import Base, engine, get_db
from .models import Scan, User
from .ratelimit import rate_limit
from .schemas import (
    AuthOut,
    LoginIn,
    ScanIn,
    ScanOut,
    ScanStatsOut,
    SignupIn,
    UserOut,
)
from .security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

logger = logging.getLogger("url_threat_analyzer")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables are ready")
    yield


app = FastAPI(
    title="URL Threat Analyzer API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Something went wrong. Please try again."},
    )


@app.get("/")
def root():
    return {
        "service": "URL Threat Analyzer API",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not reachable.",
        )
    return {"status": "ok"}


@app.post(
    "/api/auth/signup",
    response_model=AuthOut,
    status_code=201,
    dependencies=[Depends(rate_limit("signup", 10, 60))],
)
def signup(payload: SignupIn, db: Session = Depends(get_db)):
    name = payload.name.strip()
    if len(name) < 2:
        raise HTTPException(
            status_code=422, detail="Name must be at least 2 characters."
        )
    email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        )
    user = User(name=name, email=email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # A parallel signup won the race against the unique email constraint.
        db.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        )
    db.refresh(user)
    return {"access_token": create_access_token(user.id), "user": user}


@app.post(
    "/api/auth/login",
    response_model=AuthOut,
    dependencies=[Depends(rate_limit("login", 10, 60))],
)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return {"access_token": create_access_token(user.id), "user": user}


@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@app.post(
    "/api/scans",
    response_model=ScanOut,
    status_code=201,
    dependencies=[Depends(rate_limit("scans", 60, 60))],
)
def create_scan(
    payload: ScanIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        result = analyze_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    scan = Scan(
        user_id=user.id,
        url=payload.url.strip(),
        normalized_url=result["normalized_url"],
        risk=result["risk"],
        score=result["score"],
        explanation=result["explanation"],
        indicators="\n".join(result["indicators"]),
    )
    db.add(scan)
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not save scan for user %s", user.id)
        raise HTTPException(
            status_code=500, detail="Could not save the scan. Please try again."
        )
    db.refresh(scan)
    return scan_to_out(scan)


@app.get("/api/scans", response_model=list[ScanOut])
def list_scans(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scans = db.scalars(
        select(Scan)
        .where(Scan.user_id == user.id)
        .order_by(desc(Scan.created_at), desc(Scan.id))
        .limit(limit)
        .offset(offset)
    ).all()
    return [scan_to_out(scan) for scan in scans]


@app.get("/api/scans/stats", response_model=ScanStatsOut)
def scan_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(
        select(Scan.risk, func.count())
        .where(Scan.user_id == user.id)
        .group_by(Scan.risk)
    ).all()
    counts = {risk: count for risk, count in rows}
    return {
        "total": sum(counts.values()),
        "high_risk": counts.get("High Risk", 0),
        "suspicious": counts.get("Suspicious", 0),
        "low_risk": counts.get("Low Risk", 0),
        "safe": counts.get("Safe", 0),
    }


@app.delete("/api/scans/{scan_id}", status_code=204)
def delete_scan(
    scan_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = db.scalar(select(Scan).where(Scan.id == scan_id, Scan.user_id == user.id))
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found.")
    db.delete(scan)
    db.commit()


@app.delete("/api/scans", status_code=204)
def clear_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.execute(Scan.__table__.delete().where(Scan.user_id == user.id))
    db.commit()


def scan_to_out(scan: Scan) -> dict:
    return {
        "id": scan.id,
        "url": scan.url,
        "risk": scan.risk,
        "score": scan.score,
        "explanation": scan.explanation,
        "indicators": [item for item in scan.indicators.splitlines() if item],
        "created_at": scan.created_at,
    }
