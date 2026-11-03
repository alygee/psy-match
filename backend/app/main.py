from fastapi import FastAPI

app = FastAPI(title="Psychology Platform API", version="0.1.0")


@app.get("/api/v1/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
