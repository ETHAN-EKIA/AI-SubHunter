"""
Cloud account API routes — balance query, deduct, top-up.
"""
from fastapi import APIRouter, Depends

from pydantic import BaseModel

from ..database import (
    deduct_cloud_minutes,
    get_cloud_account,
    top_up_cloud,
)
from ..auth import require_admin

router = APIRouter(prefix="/api/cloud", tags=["cloud"])


class CloudStatusRequest(BaseModel):
    device_id: str


class CloudDeductRequest(BaseModel):
    device_id: str
    minutes: float


class CloudTopupRequest(BaseModel):
    device_id: str
    minutes: float
    plan_type: str = "standard"


def _ok(data, message: str = "ok"):
    return {"success": True, "data": data, "message": message}


def _fail(message: str, data=None):
    return {"success": False, "data": data, "message": message}


@router.post("/status")
def cloud_status(body: CloudStatusRequest):
    account = get_cloud_account(body.device_id)
    return _ok({
        "remain_minutes": account["remain_minutes"],
        "plan_type": account["plan_type"],
    })


@router.post("/deduct")
def cloud_deduct(body: CloudDeductRequest):
    ok = deduct_cloud_minutes(body.device_id, body.minutes)
    if ok:
        account = get_cloud_account(body.device_id)
        return _ok({"remain_minutes": account["remain_minutes"]})
    return _fail("云端时长不足")


@router.post("/topup")
def cloud_topup(body: CloudTopupRequest, admin=Depends(require_admin)):
    top_up_cloud(body.device_id, body.minutes, body.plan_type)
    account = get_cloud_account(body.device_id)
    return _ok({"remain_minutes": account["remain_minutes"]})
