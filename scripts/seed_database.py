"""Run from the project root: python -m scripts.seed_database (fictional data)."""
from backend import services as svc
from backend.database import init_db
from backend.schemas import OnboardingCreate, TicketCreate

init_db()
if not svc.rows("SELECT 1 FROM employees"):
    svc.create_ticket(TicketCreate(employee_id="EMP001", name="Asha Sample", department="Finance",
        category="Network", description="Laptop cannot join Wi-Fi", priority="High"))
    svc.create_onboarding(OnboardingCreate(employee_id="EMP002", name="Ravi Example", department="Engineering"))
    print("Sample data added")
else:
    print("Database already has data; nothing changed")
