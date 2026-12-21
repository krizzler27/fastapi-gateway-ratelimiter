from fastapi import FastAPI
from fastapi.responses import JSONResponse
from server.router import entryapi

app = FastAPI(title="api-rate-limiter")

@app.get("/health")
def health():
    return JSONResponse(
        content={"Message":"Server is healthy"},
        status_code=200
    )

app.include_router(entryapi.router)
