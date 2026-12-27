from fastapi import APIRouter, Depends, HTTPException, Query
from datetime import datetime, timezone
from ..auth import current_user, require_roles, hash_password, verify_password, issue_token
from ..schemas import JobCreate, ApplyRequest, StatusUpdate, GenerateAssessmentRequest
from ..store import all_items, get_item, add_item, update_item, already_applied, create_user, get_user_by_email
from ..services.eligibility import check_eligibility, skill_match
from ..services.grok import generate_questions

router = APIRouter()

@router.get("/health")
def health():
    return {"status":"ok", "service":"smart-placement-api"}



@router.post("/auth/register")
def register(payload: dict):
    name=str(payload.get("name","")).strip()
    email=str(payload.get("email","")).strip().lower()
    password=str(payload.get("password",""))
    role=str(payload.get("role","")).strip().lower()
    if len(name)<2: raise HTTPException(400,"Please enter your full name.")
    if "@" not in email or "." not in email.split("@")[-1]: raise HTTPException(400,"Please enter a valid email address.")
    if len(password)<8: raise HTTPException(400,"Password must contain at least 8 characters.")
    if role not in {"student","hr","placement"}: raise HTTPException(400,"Please select a valid account role.")
    user=create_user(email,name,role,hash_password(password))
    if not user: raise HTTPException(409,"An account with this email already exists. Please sign in.")
    return {"token":issue_token(user),"user":user}

@router.post("/auth/login")
def login(payload: dict):
    email=str(payload.get("email","")).strip().lower()
    password=str(payload.get("password",""))
    user=get_user_by_email(email)
    if not user or not verify_password(password,user["password_hash"]):
        raise HTTPException(401,"Incorrect email or password.")
    public={k:user[k] for k in ("uid","email","name","role","created_at")}
    return {"token":issue_token(public),"user":public}

@router.get("/auth/demo")
def demo_login(role: str = Query(..., pattern="^(student|hr|placement)$")):
    from ..config import settings
    if not settings.allow_demo_auth:
        raise HTTPException(403, "Demo authentication is disabled")
    return {"token": f"demo-{role}", "role": role, "mode":"DEVELOPMENT ONLY"}

@router.get("/users/me")
def me(user=Depends(current_user)):
    return user

@router.get("/jobs")
def jobs(user=Depends(current_user), search: str = ""):
    items = [j for j in all_items("jobs") if j.get("status") == "published"]
    if user["role"] in {"hr", "placement"}:
        own = [j for j in all_items("jobs") if j.get("created_by") == user["uid"]]
        known = {j["id"] for j in items}
        items += [j for j in own if j["id"] not in known]
    if search:
        s = search.lower()
        items = [j for j in items if s in (j.get("title","")+" "+j.get("company","")+" "+j.get("location","")+" "+" ".join(j.get("technical_skills",[]))).lower()]
    return items

@router.post("/jobs")
def create_job(payload: JobCreate, user=Depends(require_roles("hr","placement"))):
    job = payload.model_dump()
    job.update({"status":"draft" if user["role"] == "hr" else "published", "created_by":user["uid"], "approval_required": user["role"] == "hr"})
    return add_item("jobs", job)

@router.post("/jobs/{job_id}/publish")
def publish_job(job_id: str, user=Depends(require_roles("placement"))):
    job = get_item("jobs", job_id)
    if not job: raise HTTPException(404, "Job not found")
    return update_item("jobs", job_id, {"status":"published", "approved_by":user["uid"], "approved_at":datetime.now(timezone.utc).isoformat()})

@router.post("/jobs/{job_id}/check-eligibility")
def eligibility(job_id: str, payload: ApplyRequest, user=Depends(require_roles("student"))):
    job = get_item("jobs", job_id)
    if not job: raise HTTPException(404, "Job not found")
    return {"eligibility":check_eligibility(job, payload.profile.model_dump()), "skill_match":skill_match(job, payload.profile.model_dump())}

def _fallback_questions(job, profile, count=8):
    skills = job.get("technical_skills") or ["Problem solving", "Communication"]
    experience = float(profile.get("experience_years", 0) or 0)
    level = "Hard" if experience >= 3 else "Medium" if experience >= 1 else "Easy"
    questions=[]
    for i in range(count):
        skill=skills[i % len(skills)]
        questions.append({"skill":skill,"subskill":"Applied knowledge","type":"short_answer","difficulty":level,"question":f"For the {job.get('title')} role, explain how you would use {skill} to solve a realistic task. Include your approach, trade-offs and how you would validate the result.","options":[],"correct_answer":"Evaluate technical accuracy, reasoning, practical steps and validation.","explanation":"Human/AI rubric: accuracy 40%, practical approach 30%, trade-offs 20%, clarity 10%.","marks":5})
    return questions

@router.post("/jobs/{job_id}/apply")
async def apply(job_id: str, payload: ApplyRequest, user=Depends(require_roles("student"))):
    job = get_item("jobs", job_id)
    if not job or job.get("status") != "published": raise HTTPException(404, "Active job not found")
    if job.get("deadline") and job["deadline"] < datetime.now(timezone.utc).date().isoformat(): raise HTTPException(400, "Application deadline has passed")
    if already_applied(job_id, user["uid"]): raise HTTPException(409, "You have already applied to this job")
    profile = payload.profile.model_dump(); profile["full_name"] = user.get("name") or profile.get("full_name")
    eligible = check_eligibility(job, profile)
    if not eligible["eligible"]: raise HTTPException(400, detail={"message":"You do not meet mandatory eligibility criteria","reasons":eligible["reasons"]})
    match = skill_match(job, profile)
    application = add_item("applications", {"job_id":job_id,"student_id":user["uid"],"student_name":profile["full_name"],"student_email":user.get("email"),"profile":profile,"company":job["company"],"job_title":job["title"],"status":"Applied","eligibility":eligible,"skill_match":match,"timeline":[{"status":"Applied","at":datetime.now(timezone.utc).isoformat()}]})
    questions=_fallback_questions(job,profile)
    generation="local_fallback"
    try:
        questions=await generate_questions(job, len(questions), 45, "auto")
        generation="grok"
    except Exception:
        pass
    assessment=add_item("assessments", {"job_id":job_id,"application_id":application["id"],"student_id":user["uid"],"job_title":job["title"],"created_by":job.get("created_by"),"duration_minutes":45,"questions":questions,"status":"assigned","generation":generation,"version":1,"answers":None})
    application=update_item("applications",application["id"],{"assessment_id":assessment["id"],"assessment_status":"Assigned"})
    add_item("notifications", {"user_id":user["uid"],"message":f"Application submitted for {job['title']}. Your assessment is ready.","read":False})
    return {**application,"assessment":{"id":assessment["id"],"status":"assigned","question_count":len(questions),"generation":generation}}

@router.get("/students/me/applications")
def my_applications(user=Depends(require_roles("student"))):
    return [a for a in all_items("applications") if a["student_id"] == user["uid"]]

@router.get("/applications")
def applications(user=Depends(require_roles("hr","placement"))):
    items=all_items("applications")
    if user["role"]=="hr":
        owned={j["id"] for j in all_items("jobs") if j.get("created_by")==user["uid"]}
        items=[a for a in items if a.get("job_id") in owned]
    return items

@router.get("/jobs/{job_id}/applications")
def job_applications(job_id: str, user=Depends(require_roles("hr","placement"))):
    items=all_items("applications")
    if user["role"]=="hr":
        owned={j["id"] for j in all_items("jobs") if j.get("created_by")==user["uid"]}
        items=[a for a in items if a.get("job_id") in owned]
    return [a for a in items if a["job_id"] == job_id]

@router.patch("/applications/{application_id}/status")
def update_status(application_id: str, payload: StatusUpdate, user=Depends(require_roles("hr","placement"))):
    allowed = {"Under Review","Shortlisted","Assessment Scheduled","Assessment Completed","Interview Scheduled","Selected","Rejected","On Hold"}
    if payload.status not in allowed: raise HTTPException(400, "Invalid recruitment status")
    app = get_item("applications", application_id)
    if not app: raise HTTPException(404, "Application not found")
    timeline = app.get("timeline", []) + [{"status":payload.status,"at":datetime.now(timezone.utc).isoformat(),"reason":payload.reason}]
    return update_item("applications", application_id, {"status":payload.status,"timeline":timeline})

@router.post("/assessments/generate")
async def assessment_generate(payload: GenerateAssessmentRequest, user=Depends(require_roles("hr"))):
    job = get_item("jobs", payload.job_id)
    if not job: raise HTTPException(404, "Job not found")
    try: questions = await generate_questions(job, payload.question_count, payload.duration_minutes, payload.difficulty)
    except Exception as exc: raise HTTPException(502, str(exc))
    return add_item("assessments", {"job_id":job["id"],"job_title":job["title"],"created_by":user["uid"],"duration_minutes":payload.duration_minutes,"questions":questions,"status":"draft","generation":"grok","version":1})

@router.get("/assessments")
def assessments(user=Depends(current_user)):
    items=all_items("assessments")
    if user["role"]=="student":
        return [{**{k:v for k,v in a.items() if k!="questions"},"questions":[{k:v for k,v in q.items() if k not in {"correct_answer","explanation"}} for q in a.get("questions",[])]} for a in items if a.get("student_id")==user["uid"]]
    if user["role"]=="hr":
        owned={j["id"] for j in all_items("jobs") if j.get("created_by")==user["uid"]}
        return [a for a in items if a.get("job_id") in owned or a.get("created_by")==user["uid"]]
    return items

@router.post("/assessments/{assessment_id}/submit")
def submit_assessment(assessment_id: str, payload: dict, user=Depends(require_roles("student"))):
    assessment=get_item("assessments",assessment_id)
    if not assessment or assessment.get("student_id")!=user["uid"]: raise HTTPException(404,"Assessment not found")
    if assessment.get("status")=="submitted": raise HTTPException(409,"Assessment already submitted")
    answers=payload.get("answers",{})
    questions=assessment.get("questions",[])
    total=sum(int(q.get("marks",1)) for q in questions) or 1
    earned=0
    for i,q in enumerate(questions):
        answer=str(answers.get(str(i),"")).strip()
        if q.get("type")=="mcq" and answer.lower()==str(q.get("correct_answer","")).strip().lower(): earned+=int(q.get("marks",1))
    score=round(earned/total*100)
    result=update_item("assessments",assessment_id,{"answers":answers,"score":score,"status":"submitted","submitted_at":datetime.now(timezone.utc).isoformat(),"evaluation_note":"MCQ answers are auto-scored. Written responses require recruiter review."})
    app=get_item("applications",assessment.get("application_id")) if assessment.get("application_id") else None
    if app: update_item("applications",app["id"],{"assessment_status":"Submitted","assessment_score":score})
    return {"assessment_id":assessment_id,"score":score,"total_marks":total,"earned_marks":earned,"status":"submitted"}

@router.get("/hr/recommendations")
def recommendations(user=Depends(require_roles("hr","placement"))):
    jobs=all_items("jobs")
    if user["role"]=="hr": jobs=[j for j in jobs if j.get("created_by")==user["uid"]]
    apps=all_items("applications"); out=[]
    for job in jobs:
        for app in apps:
            if app.get("job_id")==job["id"]:
                match=app.get("skill_match",{}); score=match.get("score",0)
                out.append({"application_id":app["id"],"student_name":app.get("student_name"),"job_title":job["title"],"company":job["company"],"match_score":score,"matched_skills":match.get("matched",[]),"missing_skills":match.get("missing",[]),"experience_years":(app.get("profile") or {}).get("experience_years",0),"assessment_score":app.get("assessment_score"),"status":app.get("status")})
    return sorted(out,key=lambda x:(x["match_score"],x.get("assessment_score") or 0),reverse=True)

@router.get("/dashboard")
def dashboard(user=Depends(current_user)):
    jobs=all_items("jobs"); apps=all_items("applications"); asses=all_items("assessments")
    if user["role"]=="student":
        apps=[a for a in apps if a.get("student_id")==user["uid"]]
        asses=[a for a in asses if a.get("student_id")==user["uid"]]
    elif user["role"]=="hr":
        own={j["id"] for j in jobs if j.get("created_by")==user["uid"]}
        jobs=[j for j in jobs if j["id"] in own]; apps=[a for a in apps if a.get("job_id") in own]; asses=[a for a in asses if a.get("job_id") in own]
    return {"active_jobs":sum(j.get("status")=="published" for j in jobs),"total_jobs":len(jobs),"applications":len(apps),"shortlisted":sum(a.get("status")=="Shortlisted" for a in apps),"selected":sum(a.get("status")=="Selected" for a in apps),"assessments":len(asses),"assessment_submitted":sum(a.get("status")=="submitted" for a in asses),"active_companies":len({j.get("company") for j in jobs}),"open_jobs":sum(j.get("status")=="published" for j in all_items("jobs")),"skill_match_average":round(sum(a.get("skill_match",{}).get("score",0) for a in apps)/len(apps)) if apps else 0,"recent_applications":sorted(apps,key=lambda a:a.get("created_at",""),reverse=True)[:5]}

@router.get("/placement/dashboard")
def placement_dashboard(user=Depends(require_roles("placement"))):
    jobs=all_items("jobs"); apps=all_items("applications")
    return {"students":len({a.get("student_id") for a in apps}),"placed_students":sum(a.get("status")=="Selected" for a in apps),"active_companies":len({j.get("company") for j in jobs}),"active_jobs":sum(j.get("status")=="published" for j in jobs),"applications":len(apps),"selected":sum(a.get("status")=="Selected" for a in apps),"status_counts":{s:sum(a.get("status")==s for a in apps) for s in ["Applied","Under Review","Shortlisted","Selected","Rejected"]}}

@router.get("/notifications")
def notifications(user=Depends(current_user)):
    return [n for n in all_items("notifications") if n.get("user_id")==user["uid"]]
