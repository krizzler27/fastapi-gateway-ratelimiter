from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from gateway import router as gateway

from httpx import AsyncClient, Limits, Timeout


@asynccontextmanager
async def lifespan(app: FastAPI):

    app.state.http = AsyncClient(
        limits = Limits(
            max_connections=25,
            max_keepalive_connections=10,
            keepalive_expiry=30.0
        ),
        timeout=Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)
    )
    yield
    await app.state.http.aclose()

app = FastAPI(title="API Gateway", lifespan=lifespan)

@app.get("/health")
def health():
    return {"Message" : "API Gateway is Healthy"}

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"error": str(exc)}
    )


app.include_router(gateway)
