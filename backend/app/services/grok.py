import json
import httpx
from ..config import settings

async def generate_questions(job: dict, count: int, duration: int, difficulty: str):
    if not settings.grok_api_key:
        raise RuntimeError("GROK_API_KEY is not configured. Add it to backend/.env to enable live Grok generation.")
    prompt = f'''Create {count} job-specific assessment questions for this role.
Role: {job["title"]}
Description: {job["description"]}
Required skills: {", ".join(job.get("technical_skills", []))}
Difficulty: {difficulty}; duration: {duration} minutes.
Return ONLY JSON: {{"questions":[{{"skill":"string","subskill":"string","type":"mcq|short_answer","difficulty":"Easy|Medium|Hard","question":"string","options":["A","B","C","D"],"correct_answer":"string","explanation":"string","marks":1}}]}}
Questions must test the listed skills, not generic trivia. Include exactly {count} questions.'''
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            "https://api.x.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.grok_api_key}", "Content-Type": "application/json"},
            json={"model": settings.grok_model, "messages":[{"role":"system","content":"You create fair, job-specific technical assessments. Output valid JSON only."},{"role":"user","content":prompt}], "temperature":0.3, "response_format":{"type":"json_object"}}
        )
        response.raise_for_status()
        payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    questions = parsed.get("questions")
    if not isinstance(questions, list) or len(questions) != count:
        raise ValueError("Grok returned an invalid question set; expected the requested number of questions.")
    for q in questions:
        if not q.get("question") or not q.get("skill") or int(q.get("marks", 0)) < 1:
            raise ValueError("Grok returned a malformed question.")
        if q.get("type") == "mcq" and (len(q.get("options", [])) < 2 or q.get("correct_answer") not in q.get("options", [])):
            raise ValueError("Grok returned an invalid MCQ.")
    return questions
