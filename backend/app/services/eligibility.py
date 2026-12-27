def check_eligibility(job: dict, profile: dict) -> dict:
    reasons = []
    if job.get("eligible_degrees") and profile.get("degree") not in job["eligible_degrees"]:
        reasons.append(f"Degree must be one of: {', '.join(job['eligible_degrees'])}")
    if job.get("eligible_branches") and profile.get("branch") not in job["eligible_branches"]:
        reasons.append(f"Branch must be one of: {', '.join(job['eligible_branches'])}")
    if job.get("graduation_years") and profile.get("graduation_year") not in job["graduation_years"]:
        reasons.append(f"Graduation year must be one of: {', '.join(map(str, job['graduation_years']))}")
    if profile.get("cgpa", 0) < job.get("min_cgpa", 0):
        reasons.append(f"CGPA must be at least {job.get('min_cgpa')}")
    if profile.get("backlogs", 0) > job.get("max_backlogs", 999):
        reasons.append(f"Backlogs must not exceed {job.get('max_backlogs')}")
    if profile.get("experience_years", 0) < job.get("min_experience", 0):
        reasons.append(f"Experience must be at least {job.get('min_experience')} years")
    return {"eligible": not reasons, "reasons": reasons}

def skill_match(job: dict, profile: dict) -> dict:
    required = {s.strip().lower(): s for s in job.get("technical_skills", [])}
    owned = {s.strip().lower(): s for s in profile.get("skills", [])}
    matched = [owned[k] for k in required.keys() & owned.keys()]
    missing = [v for k, v in required.items() if k not in owned]
    score = round(len(matched) / len(required) * 100) if required else 0
    return {"score": score, "matched": sorted(matched), "missing": missing}
