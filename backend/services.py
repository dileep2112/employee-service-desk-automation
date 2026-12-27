"""Business logic. Intent detection is rule-based, not a trained model."""
import logging, re
from datetime import timedelta
from pydantic import ValidationError
from .database import connect
from .schemas import LeaveCreate, OnboardingCreate, TicketCreate

log = logging.getLogger("servicedesk")
# Sample entitlements (days per year). NOT a real company policy.
POLICY = {"Casual": 12, "Sick": 10, "Earned": 15}
TASKS = ["information", "documents", "equipment", "accounts", "orientation"]

class NotFound(Exception): pass
class Conflict(Exception): pass

def rows(sql, args=()):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args)]

def record(con, entity, event):
    con.execute("INSERT INTO workflow_history(entity,event) VALUES(?,?)", (entity, event))
    log.info("%s: %s", entity, event)

def save_employee(con, d):
    con.execute("INSERT OR IGNORE INTO employees VALUES(?,?,?)", (d.employee_id, d.name, d.department))
    row = con.execute("SELECT name FROM employees WHERE employee_id=?", (d.employee_id,)).fetchone()
    if row["name"].casefold() != d.name.casefold():
        raise Conflict("Employee ID belongs to a different name")

TICKETS = "SELECT t.*, e.name, e.department FROM tickets t JOIN employees e USING(employee_id)"

def get_ticket(tid):
    found = rows(TICKETS + " WHERE ticket_id=?", (tid.upper(),))
    if not found:
        raise NotFound("Ticket not found")
    history = rows("SELECT event, created_at FROM workflow_history WHERE entity=? ORDER BY id", (tid.upper(),))
    return found[0] | {"history": history}

def list_tickets(search="", status=""):
    q = f"%{search}%"
    return rows(TICKETS + " WHERE (ticket_id LIKE ? OR t.employee_id LIKE ? OR e.name LIKE ? OR description LIKE ?)"
                " AND (?='' OR status=?) ORDER BY t.id DESC", (q, q, q, q, status, status))

def create_ticket(d: TicketCreate):
    with connect() as con:
        save_employee(con, d)
        cur = con.execute("INSERT INTO tickets(employee_id,category,description,priority) VALUES(?,?,?,?)",
                          (d.employee_id, d.category, d.description, d.priority))
        tid = f"IT-{cur.lastrowid:05d}"
        con.execute("UPDATE tickets SET ticket_id=? WHERE id=?", (tid, cur.lastrowid))
        record(con, tid, "Ticket created (Open)")
    return get_ticket(tid)

def update_ticket(tid, d):
    tid = get_ticket(tid)["ticket_id"]
    changes = d.model_dump(exclude_none=True)
    if not changes:
        raise Conflict("Nothing to update")
    with connect() as con:
        for col, val in changes.items():  # column names come from the schema only
            con.execute(f"UPDATE tickets SET {col}=? WHERE ticket_id=?", (val, tid))
            record(con, tid, f"{col} changed to {val}")
    return get_ticket(tid)

def create_leave(d: LeaveCreate):
    span = (d.end_date - d.start_date).days + 1
    days = sum((d.start_date + timedelta(i)).weekday() < 5 for i in range(span))
    with connect() as con:
        con.execute("BEGIN IMMEDIATE")
        if not con.execute("SELECT 1 FROM employees WHERE employee_id=?", (d.employee_id,)).fetchone():
            raise NotFound("Employee not found. Start onboarding or seed sample data first")
        if days == 0:
            raise Conflict("The selected dates contain no weekdays")
        if con.execute("SELECT 1 FROM leave_requests WHERE employee_id=? AND start_date<=? AND end_date>=?",
                       (d.employee_id, str(d.end_date), str(d.start_date))).fetchone():
            raise Conflict("Dates overlap an existing leave request")
        used = con.execute("SELECT COALESCE(SUM(days),0) FROM leave_requests WHERE employee_id=? AND leave_type=?"
                           " AND substr(start_date,1,4)=?", (d.employee_id, d.leave_type, str(d.start_date.year))).fetchone()[0]
        if used + days > POLICY[d.leave_type]:
            raise Conflict(f"Exceeds sample {d.leave_type} allowance: {POLICY[d.leave_type] - used} day(s) left")
        cur = con.execute("INSERT INTO leave_requests(employee_id,leave_type,start_date,end_date,days,reason)"
                          " VALUES(?,?,?,?,?,?)", (d.employee_id, d.leave_type, str(d.start_date), str(d.end_date), days, d.reason))
        record(con, f"LV-{cur.lastrowid:05d}", "Leave request submitted (Pending)")
    return rows("SELECT * FROM leave_requests WHERE id=?", (cur.lastrowid,))[0]

def list_onboarding(employee_id=None):
    out = rows("SELECT o.*, e.name, e.department FROM onboarding o JOIN employees e USING(employee_id)")
    for r in out:
        r["progress"] = round(100 * sum(r[t] for t in TASKS) / len(TASKS))
        r["status"] = "Completed" if r["progress"] == 100 else "Active"
    return [r for r in out if employee_id in (None, r["employee_id"])]

def create_onboarding(d: OnboardingCreate):
    with connect() as con:
        save_employee(con, d)
        if con.execute("SELECT 1 FROM onboarding WHERE employee_id=?", (d.employee_id,)).fetchone():
            raise Conflict("Onboarding record already exists")
        con.execute("INSERT INTO onboarding(employee_id) VALUES(?)", (d.employee_id,))
        record(con, d.employee_id, "Onboarding started")
    return list_onboarding(d.employee_id)[0]

def update_onboarding(employee_id, d):
    if not list_onboarding(employee_id):
        raise NotFound("Onboarding record not found")
    with connect() as con:
        con.execute(f"UPDATE onboarding SET {d.task}=? WHERE employee_id=?", (int(d.done), employee_id))
        record(con, employee_id, f"{d.task} marked {'done' if d.done else 'not done'}")
    return list_onboarding(employee_id)[0]

def classify(message):
    m = message.lower()
    rules = [  # first match wins, so specific intents come first
        ("ticket_status", r"it-\d+|(status|check|track).*ticket|ticket.*status"),
        ("leave_policy", r"(how (many|much)|policy|eligib|balance|available).*(leave|days)|leave.*(policy|eligib|balance)"),
        ("apply_leave", r"\b(leave|vacation|day off|time off)\b"),
        ("onboarding", r"onboard|new (joiner|hire|employee)"),
        ("it_support", r"laptop|wi-?fi|network|password|printer|software|vpn|monitor|keyboard|email"),
    ]
    return next((name for name, rx in rules if re.search(rx, m)), "unsupported")

FLOWS = {
    "it_support": (TicketCreate, create_ticket, ["employee_id", "name", "department"]),
    "apply_leave": (LeaveCreate, create_leave, ["employee_id", "leave_type", "start_date", "end_date", "reason"]),
    "onboarding": (OnboardingCreate, create_onboarding, ["employee_id", "name", "department"]),
}

def chat(message, data):
    intent = classify(message)
    def answer(reply, missing=()):
        return {"intent": intent, "reply": reply, "missing": list(missing)}
    if intent == "unsupported":
        return answer("I can help with IT problems, leave, onboarding and ticket status. Please rephrase.")
    if intent == "leave_policy":
        return answer("Sample policy (weekdays per year): " + ", ".join(f"{k} {v}" for k, v in POLICY.items()))
    if intent == "ticket_status":
        found = re.search(r"it-\d+", f"{message} {data.get('ticket_id', '')}", re.I)
        if not found:
            return answer("What is your ticket ID (for example IT-00001)?", ["ticket_id"])
        try:
            t = get_ticket(found[0])
        except NotFound as e:
            return answer(str(e))
        return answer(f"{t['ticket_id']} is {t['status']} with {t['priority']} priority.")
    model, action, required = FLOWS[intent]
    missing = [f for f in required if not data.get(f, "").strip()]
    if missing:
        hint = {"leave_type": " (Casual, Sick or Earned)", "start_date": " (YYYY-MM-DD)", "end_date": " (YYYY-MM-DD)"}
        return answer(f"Please enter your {missing[0].replace('_', ' ')}{hint.get(missing[0], '')}.", missing)
    fields = {f: data[f] for f in required}
    if "leave_type" in fields:
        fields["leave_type"] = fields["leave_type"].strip().title()
    if intent == "it_support":
        m = message.lower()
        category = "Network" if re.search("wi-?fi|network|vpn", m) else "Access" if "password" in m else "Other"
        fields |= {"category": category, "description": message}
    try:
        result = action(model(**fields))
    except ValidationError as e:
        err = e.errors()[0]
        return answer(f"Invalid {' '.join(map(str, err['loc'])) or 'input'}: {err['msg']}. Please start again.")
    except (NotFound, Conflict) as e:
        return answer(f"{e}.")
    if intent == "it_support":
        return answer(f"Ticket {result['ticket_id']} created. Status: {result['status']}.")
    return answer("Leave request submitted and pending." if intent == "apply_leave" else "Onboarding record created.")

def dashboard():
    count = lambda sql: rows(sql)[0]["n"]
    return {
        "total_tickets": count("SELECT COUNT(*) n FROM tickets"),
        "open_tickets": count("SELECT COUNT(*) n FROM tickets WHERE status IN ('Open','In Progress')"),
        "resolved_tickets": count("SELECT COUNT(*) n FROM tickets WHERE status IN ('Resolved','Closed')"),
        "pending_leave": count("SELECT COUNT(*) n FROM leave_requests WHERE status='Pending'"),
        "active_onboarding": sum(r["status"] == "Active" for r in list_onboarding()),
        "by_priority": rows("SELECT priority, COUNT(*) tickets FROM tickets GROUP BY priority"),
        "by_department": rows("SELECT department, COUNT(*) tickets FROM tickets JOIN employees USING(employee_id) GROUP BY department"),
        "recent": rows("SELECT * FROM workflow_history ORDER BY id DESC LIMIT 10"),
    }
