from app.services.eligibility import check_eligibility, skill_match

def test_mandatory_eligibility_is_deterministic():
    job = {"eligible_degrees":["B.Tech"],"eligible_branches":["CSE"],"graduation_years":[2027],"min_cgpa":7.5,"max_backlogs":0,"min_experience":0}
    profile = {"degree":"B.Tech","branch":"ECE","graduation_year":2027,"cgpa":9.2,"backlogs":0,"experience_years":0}
    result = check_eligibility(job, profile)
    assert result["eligible"] is False
    assert any("Branch" in reason for reason in result["reasons"])

def test_skill_match_is_separate_from_eligibility():
    job = {"technical_skills":["Python","SQL","FastAPI"]}
    profile = {"skills":["python","sql"]}
    result = skill_match(job, profile)
    assert result["score"] == 67
    assert result["missing"] == ["FastAPI"]
