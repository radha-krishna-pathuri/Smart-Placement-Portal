def initialize_firebase():
    from .config import settings
    if not settings.firebase_credentials_path:
        return False
    try:
        import firebase_admin
        from firebase_admin import credentials
        if not firebase_admin._apps:
            cred = credentials.Certificate(settings.firebase_credentials_path)
            firebase_admin.initialize_app(cred, {"projectId": settings.firebase_project_id or None})
        return True
    except Exception as exc:
        raise RuntimeError(f"Firebase initialization failed: {exc}") from exc
