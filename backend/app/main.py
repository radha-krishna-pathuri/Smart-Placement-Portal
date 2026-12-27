from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .firebase import initialize_firebase
from .store import init_db
from .routes.api import router

app = FastAPI(title="Smart Placement Portal API", version="1.1.0", description="Student placement, recruitment and assessment API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api")

@app.on_event("startup")
def startup():
    init_db()
    initialize_firebase()
