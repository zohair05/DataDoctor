# main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

from config import STATIC_DIR, TEMPLATE_DIR
from routes.api import router as api_router

app = FastAPI(title="DataDoctor", version="1.0.0")

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include API routes
app.include_router(api_router, prefix="/api")

# Serve pure HTML (No Jinja2)
@app.get("/")
async def dashboard_home():
    return FileResponse(str(TEMPLATE_DIR / "index.html"))

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)