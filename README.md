# AI-Powered Employee Service Desk Automation Assistant

**Live app:** https://employee-service-desk-automation-evt8dtotstypdbxy6ha7iz.streamlit.app/

**API docs:** https://employee-service-desk-automation.onrender.com/docs

The free backend may take a short while to wake up. This is a demo with no login, so please use only made-up data.

## Overview
**Problem:** routine HR, IT and onboarding requests are slow to handle by hand.

**Solution:** a Streamlit app and FastAPI backend that route chat and form requests into tracked workflows.

## Features
- Chat assistant with rule-based intent classification
- IT support tickets with status, priority and history
- Leave requests checked against a sample policy
- Employee onboarding checklist with progress tracking
- Dashboard and analytics

## Tech stack
Python, FastAPI, Uvicorn, Pydantic, SQLite, Streamlit, Pytest

## Architecture
```mermaid
flowchart LR
  UI[Streamlit] -->|REST/JSON| API[FastAPI] --> S[Services and workflows] --> DB[(SQLite)]
```
```mermaid
flowchart TD
  M[Message] --> C{Intent}
  C -->|IT / leave / onboarding| Q[Collect missing fields] --> V[Validate] --> R[Save and log]
  C -->|policy / status| A[Answer]
  C -->|unknown| H[Explain supported topics]
```

## Database
`employees` is referenced by `tickets`, `leave_requests` and `onboarding`. `workflow_history` logs events.

## API (Swagger at /docs)
| Method | Path |
|---|---|
| GET | `/`, `/health`, `/api/dashboard`, `/api/hr/policies` |
| POST | `/api/chat`, `/api/tickets`, `/api/hr/leave-requests`, `/api/onboarding` |
| GET | `/api/tickets`, `/api/tickets/{id}`, `/api/hr/leave-requests`, `/api/onboarding` |
| PUT | `/api/tickets/{id}`, `/api/onboarding/{employee_id}` |

## Run on Windows (PowerShell)
```powershell
git clone https://github.com/dileep2112/employee-service-desk-automation.git
cd employee-service-desk-automation
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.seed_database
python -m uvicorn backend.main:app --reload
```
In a second terminal, from the same folder:
```powershell
.\venv\Scripts\Activate.ps1
python -m streamlit run frontend/app.py
```
Open http://localhost:8501

## Tests
```powershell
python -m pytest -v
```

## Screenshots

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Chat assistant
![Chat assistant](screenshots/chat.png)

### IT tickets
![IT tickets](screenshots/tickets.png)

### Onboarding
![Onboarding](screenshots/onboarding.png)

## Deployment
The frontend runs on Streamlit Community Cloud and the backend on Render. These are the steps.

### Backend on Render
1. Create a **Web Service** from this repository.
2. Build command: `pip install -r requirements.txt`
3. Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
4. Check that `/health` on the service address returns `{"status":"ok"}`.

### Frontend on Streamlit Community Cloud
1. Create an app from this repository, branch `main`, main file `frontend/app.py`.
2. Under **Advanced settings > Secrets**, add your backend address:
```toml
API_URL = "https://your-backend-name.onrender.com"
```
3. Deploy.

SQLite data on ephemeral hosting is lost on restart or redeploy. Use a persistent disk (set `DATABASE_PATH`) or a hosted database.

## IBM integration (not implemented)
A future watsonx Orchestrate or Assistant integration could call these REST endpoints, using the OpenAPI file at `/openapi.json`. It needs an IBM Cloud or watsonx account with suitable access and a public HTTPS backend. Add authentication first, and follow IBM's official documentation.

## Limitations
- No authentication or roles, so anyone with access can read and change records. Use fictional data only.
- Keyword matching can misread requests.
- Leave stays Pending (no approvals), and holidays are ignored.
- No external IT or HR systems are connected.

## Future enhancements
Authentication, leave approval, optional LLM classifier with rule fallback, watsonx integration.

## Learning outcomes
REST API design, input validation, SQL relationships, workflow routing and testing.

## License
MIT
