from contextlib import asynccontextmanager

from fastapi import FastAPI
import os
from fastapi.middleware.cors import CORSMiddleware

from database import engine
from models import Base
from routes.billing import router as billing_router
from routes.proxy import router as proxy_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(title="MpesaAI Gateway", lifespan=lifespan)

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "https://yourdomain.com").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(proxy_router)
app.include_router(billing_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
