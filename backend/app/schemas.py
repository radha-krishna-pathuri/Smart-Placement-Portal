from pydantic import BaseModel, Field
from typing import Optional

class JobCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    company: str = Field(min_length=2, max_length=120)
    location: str = "Not specified"
    type: str = "Full-time"
    description: str = Field(min_length=20)
    technical_skills: list[str] = []
    soft_skills: list[str] = []
    min_cgpa: float = Field(default=0, ge=0, le=10)
    eligible_degrees: list[str] = []
    eligible_branches: list[str] = []
    graduation_years: list[int] = []
    max_backlogs: int = Field(default=0, ge=0)
    min_experience: float = Field(default=0, ge=0)
    salary: str = "Not disclosed"
    vacancies: int = Field(default=1, ge=1)
    deadline: str = ""

class StudentProfile(BaseModel):
    full_name: str
    college: str = ""
    department: str = ""
    degree: str = "B.Tech"
    branch: str = "CSE"
    graduation_year: int = 2027
    cgpa: float = Field(default=8.0, ge=0, le=10)
    backlogs: int = Field(default=0, ge=0)
    skills: list[str] = []
    experience_years: float = 0

class ApplyRequest(BaseModel):
    profile: StudentProfile

class StatusUpdate(BaseModel):
    status: str
    reason: Optional[str] = None

class GenerateAssessmentRequest(BaseModel):
    job_id: str
    question_count: int = Field(default=8, ge=3, le=30)
    duration_minutes: int = Field(default=45, ge=10, le=240)
    difficulty: str = "auto"
