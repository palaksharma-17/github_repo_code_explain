from fastapi import FastAPI

from app.api.repositories import router as repository_router


app = FastAPI(
    title="GitHub Repository Code Explainer",
    description="Backend for analyzing GitHub repositories",
    version="0.1.0"
)


app.include_router(repository_router)


@app.get("/")
def root():
    return {
        "message": "GitHub Code Explainer API is running"
    }