from fastapi import FastAPI, Depends, HTTPException, Request, Response, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from contextlib import asynccontextmanager
import os
import sys
import secrets

# Add the signal project root to Python path
SIGNAL_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, SIGNAL_ROOT)

from signald.db import get_db, load_entries, save_entry, get_entry, update_entry, delete_entry, search_entries, get_stats, enqueue_job, get_jobs_feed, retry_job, truncate
from signald.pipeline import run_pipeline, PipelineError
from signald.providers import get_provider_chain
from signald.config import CAT_COLORS, CAT_LABELS
from signald.auth import is_password_set, verify_password, set_password

from api import entries, jobs, stats, analyze, providers

security = HTTPBasic(auto_error=False)
SESSION_COOKIE = "signal_session"
SESSIONS: dict[str, bool] = {}  # In-memory session store (replace with Redis for production)

def verify_session(request: Request, credentials: HTTPBasicCredentials | None = Depends(security)) -> bool:
    """Verify authentication via session cookie or HTTP Basic Auth."""
    # Check session cookie
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id and SESSIONS.get(session_id):
        return True
    
    # Check HTTP Basic Auth
    if credentials:
        if verify_password(credentials.password):
            # Create session
            new_session = secrets.token_urlsafe(32)
            SESSIONS[new_session] = True
            # Note: We can't set cookie here, client needs to call /login
            return True
    
    # No password set = open access
    if not is_password_set():
        return True
    
    raise HTTPException(
        status_code=401,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Basic"},
    )

def require_auth(auth_ok: bool = Depends(verify_session)) -> bool:
    return auth_ok

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: requeue running jobs
    from signald.db import requeue_running_jobs
    requeue_running_jobs()
    yield
    # Shutdown: nothing needed

app = FastAPI(
    title="SIGNAL API",
    description="Tech Intelligence Digest API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://signal.sequoiaanalytics.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Auth endpoints
@app.post("/api/auth/login")
async def login(response: Response, password: str = Form(...)):
    """Login with password, returns session cookie."""
    if not verify_password(password):
        raise HTTPException(status_code=401, detail="Invalid password")
    session_id = secrets.token_urlsafe(32)
    SESSIONS[session_id] = True
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60*60*24*30,  # 30 days
    )
    return {"ok": True}

@app.post("/api/auth/setup")
async def setup_password(response: Response, password: str = Form(...)):
    """Set initial password (only works if no password is set)."""
    if is_password_set():
        raise HTTPException(status_code=400, detail="Password already set")
    set_password(password)
    session_id = secrets.token_urlsafe(32)
    SESSIONS[session_id] = True
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60*60*24*30,
    )
    return {"ok": True}

@app.post("/api/auth/logout")
async def logout(response: Response, request: Request):
    """Logout and clear session."""
    session_id = request.cookies.get(SESSION_COOKIE)
    if session_id:
        SESSIONS.pop(session_id, None)
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="lax")
    return {"ok": True}

@app.get("/api/auth/status")
async def auth_status(request: Request):
    """Check if authenticated and if password is set."""
    session_id = request.cookies.get(SESSION_COOKIE)
    authenticated = bool(session_id and SESSIONS.get(session_id))
    return {
        "authenticated": authenticated,
        "password_set": is_password_set(),
    }

# Include routers with auth dependency
app.include_router(entries.router, prefix="/api", dependencies=[Depends(require_auth)])
app.include_router(jobs.router, prefix="/api", dependencies=[Depends(require_auth)])
app.include_router(stats.router, prefix="/api", dependencies=[Depends(require_auth)])
app.include_router(analyze.router, prefix="/api", dependencies=[Depends(require_auth)])
app.include_router(providers.router, prefix="/api", dependencies=[Depends(require_auth)])

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8010)