import os
from collections import Counter
from html import escape
import requests
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Employee Service Desk", page_icon="🛠️", layout="wide")

st.markdown("""<style>
.block-container{padding-top:3rem;max-width:1200px}
[data-testid="stSidebar"]{background:#f6f7f6;border-right:1px solid #e6e8e6}
[data-testid="stSidebar"] button{justify-content:flex-start;border:0;background:transparent}
[data-testid="stSidebar"] button[kind="primary"]{background:#111;color:#fff}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:12px}
.two{grid-template-columns:repeat(auto-fit,minmax(340px,1fr))}
.card{border:1px solid #e6e8e6;border-radius:12px;padding:14px 16px;background:#fff;color:#14201a;overflow-x:auto}
.card small{color:#6b746e}.big{font-size:28px;font-weight:700;margin-top:6px}
.row{display:flex;justify-content:space-between;gap:8px;padding:10px 0;border-bottom:1px solid #eee}
.tag{border-radius:6px;padding:2px 8px;font-size:12px;white-space:nowrap;height:fit-content}
.Open{background:#fff1dc;color:#9a5b00}.InProgress{background:#f0e6ff;color:#6b2fb3}
.Resolved,.Closed{background:#e3f6e6;color:#1d7a35}
.bar{height:14px;border-radius:5px;background:#b5e341;margin:4px 0 10px}
.card table{width:100%;border-collapse:collapse}.card td,.card th{text-align:left;padding:8px;border:0;border-bottom:1px solid #eee}
</style>""", unsafe_allow_html=True)

def api(method, path, **kw):
    try:
        with st.spinner("Working..."):
            r = requests.request(method, API + path, timeout=15, **kw)
    except requests.RequestException:
        st.error(f"Cannot reach the API at {API}. Start the backend, then reload.")
        st.stop()
    if r.ok:
        return r.json()
    try:
        detail = r.json()["detail"]
        if isinstance(detail, list):
            detail = "; ".join(f"{d['loc'][-1]}: {d['msg']}" for d in detail)
    except (ValueError, KeyError):
        detail = r.text
    st.error(detail)

def table(data, empty):
    if data:
        st.dataframe(data, hide_index=True)
    else:
        st.info(empty)

def tag(status):
    return f'<span class="tag {status.replace(" ", "")}">{escape(status)}</span>'

def home():
    d, items = api("GET", "/api/dashboard"), api("GET", "/api/tickets")
    cards = [("Total tickets", "total_tickets"), ("Open tickets", "open_tickets"), ("Resolved tickets", "resolved_tickets"),
             ("Pending leave", "pending_leave"), ("Active onboarding", "active_onboarding")]
    html = "".join(f'<div class="card"><small>{n}</small><div class="big">{d[k]}</div></div>' for n, k in cards)
    st.markdown(f'<div class="grid">{html}</div>', unsafe_allow_html=True)
    view = st.radio("Show tickets", ["All", "Open", "In Progress", "Resolved"], horizontal=True)
    shown = [t for t in items if view in ("All", t["status"])]
    queue = "".join(f'<div class="row"><div><b>{escape(t["name"])}</b><br><small>{escape(t["description"][:60])}</small></div>{tag(t["status"])}</div>'
                    for t in shown[:3]) or "<p>No tickets here yet.</p>"
    counts = Counter(t["category"] for t in items)
    bars = "".join(f'<small>{escape(c)}: {n}</small><div class="bar" style="width:{100*n/len(items):.0f}%"></div>'
                   for c, n in counts.most_common()) or "<p>No data yet.</p>"
    body = "".join(f'<tr><td>{t["ticket_id"]}</td><td>{escape(t["description"][:50])}</td><td>{escape(t["name"])}</td><td>{tag(t["status"])}</td><td>{t["priority"]}</td></tr>'
                   for t in shown[:8])
    st.markdown(f'<div class="grid two"><div class="card"><b>Latest tickets</b>{queue}</div>'
                f'<div class="card"><b>Tickets by category</b><br><br>{bars}</div></div>'
                '<div class="card"><b>Recent tickets</b><table><tr><th>Ticket ID</th><th>Subject</th><th>Employee</th><th>Status</th><th>Priority</th></tr>'
                f'{body}</table></div>', unsafe_allow_html=True)

def analytics():
    d = api("GET", "/api/dashboard")
    for title, key, x in [("Tickets by priority", "by_priority", "priority"), ("Tickets by department", "by_department", "department")]:
        st.subheader(title)
        if d[key]:
            st.bar_chart(d[key], x=x, y="tickets")
        else:
            st.info("No tickets yet.")

def assistant():
    state = st.session_state
    state.setdefault("log", [])
    state.setdefault("pending", None)
    if st.button("Start over"):
        state.log, state.pending = [], None
    text = st.chat_input("For example: My laptop is not connecting to Wi-Fi")
    if text:
        p = state.pending
        if p:
            p["data"][p["field"]] = text
        else:
            p = {"message": text, "data": {}}
        res = api("POST", "/api/chat", json={"message": p["message"], "data": p["data"]})
        if res:
            state.log += [("user", text), ("assistant", res["reply"])]
            state.pending = p | {"field": res["missing"][0]} if res["missing"] else None
    for role, msg in state.log:
        st.chat_message(role).write(msg)
    if not state.log:
        st.info("Describe an IT problem, ask about leave, start onboarding or check a ticket.")

def tickets():
    with st.form("new"):
        a, b, c = st.columns(3)
        body = {"employee_id": a.text_input("Employee ID", placeholder="EMP001"), "name": b.text_input("Name"),
                "department": c.text_input("Department"),
                "category": a.selectbox("Category", ["Network", "Hardware", "Software", "Access", "Other"]),
                "priority": b.selectbox("Priority", ["Low", "Medium", "High", "Critical"], index=1),
                "description": st.text_area("Describe the issue")}
        if st.form_submit_button("Create ticket") and (res := api("POST", "/api/tickets", json=body)):
            st.success(f"Ticket {res['ticket_id']} created")
    data = api("GET", "/api/tickets", params={"search": st.text_input("Search tickets")})
    table(data, "No matching tickets.")
    if data:
        tid = st.selectbox("Ticket to manage", [t["ticket_id"] for t in data])
        t = api("GET", f"/api/tickets/{tid}")
        statuses, priorities = ["Open", "In Progress", "Resolved", "Closed"], ["Low", "Medium", "High", "Critical"]
        status = st.selectbox("Status", statuses, statuses.index(t["status"]), key=f"s{tid}")
        priority = st.selectbox("New priority", priorities, priorities.index(t["priority"]), key=f"p{tid}")
        if st.button("Save changes") and api("PUT", f"/api/tickets/{tid}", json={"status": status, "priority": priority}):
            st.rerun()
        table(t["history"], "No history.")

def leave():
    st.caption("Sample policy for demonstration, not a real company policy.")
    st.table(api("GET", "/api/hr/policies")["days_per_year"])
    with st.form("leave"):
        body = {"employee_id": st.text_input("Employee ID", placeholder="EMP001"),
                "leave_type": st.selectbox("Leave type", ["Casual", "Sick", "Earned"]),
                "start_date": str(st.date_input("Start date")), "end_date": str(st.date_input("End date")),
                "reason": st.text_input("Reason")}
        if st.form_submit_button("Request leave") and api("POST", "/api/hr/leave-requests", json=body):
            st.success("Leave requested. It is pending.")
    table(api("GET", "/api/hr/leave-requests"), "No leave requests yet.")

def onboarding():
    with st.form("onboard"):
        body = {"employee_id": st.text_input("Employee ID"), "name": st.text_input("Name"),
                "department": st.text_input("Department")}
        if st.form_submit_button("Start onboarding") and api("POST", "/api/onboarding", json=body):
            st.success("Onboarding started")
    records = api("GET", "/api/onboarding")
    if not records:
        st.info("No onboarding records yet.")
    for r in records:
        eid = r["employee_id"]
        with st.expander(f"{r['name']} ({eid}), {r['progress']}% complete"):
            st.progress(r["progress"] / 100)
            for task in ["information", "documents", "equipment", "accounts", "orientation"]:
                done = st.checkbox(task.title(), bool(r[task]), key=f"{eid}{task}")
                if done != bool(r[task]) and api("PUT", f"/api/onboarding/{eid}", json={"task": task, "done": done}):
                    st.rerun()

def system():
    st.write(api("GET", "/health"))
    st.write(f"API base: {API}. Swagger documentation: {API}/docs")
    st.write("Intent detection is rule-based. No IBM or LLM service is connected.")

pages = {"Home dashboard": home, "Chat assistant": assistant, "IT support tickets": tickets,
         "HR leave": leave, "Onboarding": onboarding, "Analytics": analytics, "System information": system}
st.session_state.setdefault("page", "Home dashboard")
def go(name):
    st.session_state.page = name
st.sidebar.markdown("### Service Desk\nEmployee support")
for group, names in [("Overview", ["Home dashboard", "Chat assistant"]),
                     ("Automation", ["IT support tickets", "HR leave", "Onboarding"]),
                     ("Reports", ["Analytics", "System information"])]:
    st.sidebar.caption(group)
    for name in names:
        st.sidebar.button(name, on_click=go, args=(name,), use_container_width=True,
                          type="primary" if st.session_state.page == name else "secondary")
st.title(st.session_state.page)
pages[st.session_state.page]()
