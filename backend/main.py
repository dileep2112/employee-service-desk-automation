import logging, sqlite3
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from . import schemas as s, services as svc
from .database import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title="Employee Service Desk API", version="1.0.0", lifespan=lifespan)

def handler(code, message=None):
    async def handle(request: Request, exc: Exception):
        if code == 500:
            logging.error("Database error", exc_info=exc)
        return JSONResponse({"detail": message or str(exc)}, status_code=code)
    return handle

app.add_exception_handler(svc.NotFound, handler(404))
app.add_exception_handler(svc.Conflict, handler(409))
app.add_exception_handler(sqlite3.Error, handler(500, "Database error"))

@app.get("/")
def root(): return {"service": app.title, "docs": "/docs"}
@app.get("/health")
def health():
    svc.rows("SELECT 1")
    return {"status": "ok"}
@app.post("/api/chat")
def chat(d: s.ChatRequest): return svc.chat(d.message, d.data)
@app.post("/api/tickets", status_code=201)
def new_ticket(d: s.TicketCreate): return svc.create_ticket(d)
@app.get("/api/tickets")
def tickets(search: str = "", status: str = ""): return svc.list_tickets(search, status)
@app.get("/api/tickets/{ticket_id}")
def ticket(ticket_id: str): return svc.get_ticket(ticket_id)
@app.put("/api/tickets/{ticket_id}")
def edit_ticket(ticket_id: str, d: s.TicketUpdate): return svc.update_ticket(ticket_id, d)
@app.post("/api/hr/leave-requests", status_code=201)
def new_leave(d: s.LeaveCreate): return svc.create_leave(d)
@app.get("/api/hr/leave-requests")
def leaves(): return svc.rows("SELECT * FROM leave_requests ORDER BY id DESC")
@app.get("/api/hr/policies")
def policies(): return {"note": "Sample policy only", "days_per_year": svc.POLICY}
@app.post("/api/onboarding", status_code=201)
def new_onboarding(d: s.OnboardingCreate): return svc.create_onboarding(d)
@app.get("/api/onboarding")
def onboarding(): return svc.list_onboarding()
@app.put("/api/onboarding/{employee_id}")
def edit_onboarding(employee_id: str, d: s.OnboardingUpdate): return svc.update_onboarding(employee_id, d)
@app.get("/api/dashboard")
def dashboard(): return svc.dashboard()
