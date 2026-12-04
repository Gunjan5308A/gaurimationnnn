from fastapi import FastAPI

app = FastAPI(
    title="Video Generator API",
    description="Backend API for video generation",
    version="1.0.0"
)


@app.get("/")
async def root():
    return {
        "message": "FastAPI backend is running!"
    }
