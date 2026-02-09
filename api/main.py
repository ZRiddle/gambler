from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import CORS_ORIGINS
from api.routers import bets, performance, books, sports, shadow, ml, clv, websocket

app = FastAPI(
    title="EVFrontRunner API",
    description="Backend API for the EVFrontRunner sports betting dashboard",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(bets.router)
app.include_router(performance.router)
app.include_router(books.router)
app.include_router(sports.router)
app.include_router(shadow.router)
app.include_router(ml.router)
app.include_router(clv.router)
app.include_router(websocket.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
