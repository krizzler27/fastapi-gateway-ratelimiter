from fastapi import APIRouter
from fastapi.requests import Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api")

@router.get("/entry")
def entry(request: Request):
    res = {"message" : "Request Completed Successfully"}
    return JSONResponse(
        content=res,
        status_code=200
    )