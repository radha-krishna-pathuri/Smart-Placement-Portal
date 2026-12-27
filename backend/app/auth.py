import base64, hashlib, hmac, json, os, secrets, time
from fastapi import Header, HTTPException
from .config import settings
from .store import get_user_by_email

_TOKEN_SECRET=os.getenv("APP_SECRET_KEY","smart-placement-local-dev-secret-change-before-deployment").encode()

def hash_password(password, salt=None):
    salt=salt or secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,210000)
    return base64.urlsafe_b64encode(salt).decode().rstrip("=")+":"+base64.urlsafe_b64encode(digest).decode().rstrip("=")

def verify_password(password, encoded):
    try:
        salt_s,digest_s=encoded.split(":")
        salt=base64.urlsafe_b64decode(salt_s+"===")
        expected=base64.urlsafe_b64decode(digest_s+"===")
        actual=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,210000)
        return hmac.compare_digest(actual,expected)
    except Exception:
        return False

def issue_token(user):
    payload={"uid":user["uid"],"email":user["email"],"name":user["name"],"role":user["role"],"exp":int(time.time())+86400*7}
    body=base64.urlsafe_b64encode(json.dumps(payload,separators=(",",":")).encode()).decode().rstrip("=")
    sig=base64.urlsafe_b64encode(hmac.new(_TOKEN_SECRET,body.encode(),hashlib.sha256).digest()).decode().rstrip("=")
    return body+"."+sig

def decode_token(token):
    try:
        body,sig=token.split(".",1)
        expected=base64.urlsafe_b64encode(hmac.new(_TOKEN_SECRET,body.encode(),hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(sig,expected): return None
        payload=json.loads(base64.urlsafe_b64decode(body+"==="))
        if payload.get("exp",0)<time.time(): return None
        return payload
    except Exception: return None

DEMO_USERS={"demo-student":{"uid":"demo-student","role":"student","name":"Aarav Student","email":"student@example.com"},"demo-hr":{"uid":"demo-hr","role":"hr","name":"Maya Recruiter","email":"hr@example.com"},"demo-placement":{"uid":"demo-placement","role":"placement","name":"Placement Officer","email":"placement@example.com"}}

def current_user(authorization: str | None = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        token=authorization[7:]
        payload=decode_token(token)
        if payload: return {k:payload[k] for k in ("uid","email","name","role")}
        if settings.allow_demo_auth and token in DEMO_USERS: return DEMO_USERS[token]
        try:
            import firebase_admin
            from firebase_admin import auth
            if firebase_admin._apps:
                decoded=auth.verify_id_token(token)
                return {"uid":decoded["uid"],"email":decoded.get("email",""),"role":decoded.get("role","student"),"name":decoded.get("name","User")}
        except Exception:
            pass
    raise HTTPException(status_code=401,detail="Sign in required. Please log in again.")

def require_roles(*roles):
    def dependency(user=__import__("fastapi").Depends(current_user)):
        if user["role"] not in roles: raise HTTPException(status_code=403,detail="You do not have permission to perform this action")
        return user
    return dependency
