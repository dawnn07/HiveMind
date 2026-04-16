# backend/main.py
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from routers import agents, conversations, discord, teams
from routers import graph as graph_router

app = FastAPI(title="HiveMind AI", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    path = request.url.path
    if path in ("/health", "/docs", "/redoc", "/openapi.json"):
        return await call_next(request)
    api_key = request.headers.get("X-API-Key")
    if api_key != settings.API_KEY:
        return JSONResponse(
            status_code=401,
            content={"error": {"code": "UNAUTHORIZED", "message": "Invalid or missing API key", "status": 401}},
        )
    return await call_next(request)


app.include_router(teams.router)
app.include_router(agents.router)
app.include_router(discord.router)
app.include_router(graph_router.router)
app.include_router(conversations.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0", "langgraph": "enabled"}
