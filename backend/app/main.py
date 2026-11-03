from fastapi import FastAPI

from app.api.routes import admin, auth, booking, psychologist, public

app = FastAPI(title="Psychology Platform API", version="0.1.0")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(public.router, prefix="/api/v1")
app.include_router(psychologist.router, prefix="/api/v1")
app.include_router(booking.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
