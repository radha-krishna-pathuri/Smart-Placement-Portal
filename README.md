# SkillBridge — Smart Placement & Internship Portal

A React/Vite frontend and FastAPI backend for student, recruiter/HR and placement-officer workflows. SQLite stores accounts, job drives, applications, assessments and notifications locally.

## Requirements
- Python 3.10+
- Node.js 18+

## Run on Windows PowerShell
Extract the ZIP, open PowerShell in the `Smart_Placement_Internship_Portal` project folder.

### Backend (PowerShell window 1)
```powershell
cd .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `backend\.env` and set a long random `APP_SECRET_KEY`. To enable xAI Grok question generation, add your own `GROK_API_KEY`. Do not commit or share this key.

Then start the API:
```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs: http://localhost:8000/docs

### Frontend (PowerShell window 2)
```powershell
cd .\frontend
npm install
npm run dev -- --host 0.0.0.0
```
Open the local URL printed by Vite, usually http://localhost:5173.

## User workflow
- Create Student, HR or Placement Officer accounts from the sign-in screen.
- Students should edit their academic profile and skills on the Job drives page before applying.
- A successful eligible application creates an assessment automatically. If `GROK_API_KEY` is configured, the backend tries Grok; otherwise it creates a clearly identified local template assessment.
- Students complete assigned assessments in the Assessments page. MCQ items are auto-scored; written answers are saved for recruiter review and are not automatically graded by the fallback evaluator.
- HR creates job drives as drafts. A Placement Officer account can publish them. Applications then appear in the live pipeline and candidate recommendations are ranked by deterministic skill overlap, with matched/missing skills shown.

## Data and integration boundaries
- Dashboard and application counts are queried from the SQLite database and refresh every 15 seconds. They are live portal transaction data, not fabricated dashboard metrics.
- The two initial job listings are sample seed records to make a fresh local installation usable. The project does **not** currently connect to external job boards, ATS platforms, resume parsing services or a hosted production database. Real applicants appear only after users register and apply in this portal.
- Candidate match scores are explainable skill-overlap scores, not an LLM hiring decision. Recruiters should review the original resume and evidence before making decisions. Resume file upload/parsing and semantic RAG search require a separately configured storage and embedding service and are not claimed as implemented.
- Grok is optional. Configure `GROK_API_KEY` in `backend/.env` for model-generated questions. Keep the key on the backend only.

## Security before deployment
Set a unique `APP_SECRET_KEY`, keep demo authentication disabled, restrict CORS to your frontend domain, use HTTPS, configure managed database/storage, add rate limits and audit logs, and obtain appropriate consent for processing student resumes and assessment data. The included SQLite/local setup is for development and evaluation, not a production multi-tenant deployment.
