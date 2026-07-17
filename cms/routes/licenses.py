"""
License management API routes.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query

from pydantic import BaseModel

from ..database import (
    activate_license_by_key,
    add_license,
    generate_license_key,
    get_license,
    list_licenses,
    log_activation,
    revoke_license,
)
from ..auth import require_admin

router = APIRouter(prefix="/api", tags=["licenses"])

LICENSE_KEY_REGEX = re.compile(r'^[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{8}$')


# ---------- Request / Response models ----------

class GenerateRequest(BaseModel):
    count: int = 1
    notes: str = ""
    expires_in_days: Optional[int] = None


class ValidateRequest(BaseModel):
    license_key: str
    machine_id: str = ""
    ip_address: str = ""


class ActivateRequest(BaseModel):
    license_key: str
    machine_id: str = ""


class RevokeRequest(BaseModel):
    license_key: str


class LoginRequest(BaseModel):
    username: str
    password: str


def _ok(data, message: str = "ok"):
    return {"success": True, "data": data, "message": message}


def _fail(message: str, data=None):
    return {"success": False, "data": data, "message": message}


# ---------- Routes ----------

@router.post("/licenses/generate")
def generate_keys(body: GenerateRequest, admin=Depends(require_admin)):
    count = max(1, min(body.count, 100))
    keys = []
    for _ in range(count):
        key = generate_license_key()
        expires_at = None
        if body.expires_in_days:
            expires_at = (datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)).strftime("%Y-%m-%d %H:%M:%S")
        add_license(key, notes=body.notes, expires_at=expires_at)
        keys.append(key)
    return _ok({"licenses": keys})


@router.post("/licenses/validate")
def validate_license(body: ValidateRequest):
    if not LICENSE_KEY_REGEX.match(body.license_key):
        return _ok({"is_valid": False, "license_level": "", "expires_at": None}, "Invalid key format")

    lic = get_license(body.license_key)
    if not lic:
        return _ok({"is_valid": False, "license_level": "", "expires_at": None}, "License key not found")

    if lic["status"] == "revoked":
        return _ok({"is_valid": False, "license_level": "", "expires_at": None}, "License key revoked")

    # Check expiry
    if lic["expires_at"]:
        try:
            exp = datetime.strptime(lic["expires_at"], "%Y-%m-%d %H:%M:%S")
            if datetime.now(timezone.utc) > exp.replace(tzinfo=timezone.utc):
                return _ok({"is_valid": False, "license_level": "", "expires_at": None}, "License key expired")
        except ValueError:
            pass

    log_activation(body.license_key, "validate", body.machine_id, body.ip_address)
    return _ok({
        "is_valid": True,
        "license_level": "pro",
        "expires_at": lic["expires_at"],
    })


@router.post("/licenses/activate")
def activate_license_endpoint(body: ActivateRequest):
    if not LICENSE_KEY_REGEX.match(body.license_key):
        return _fail("Invalid key format")

    lic = get_license(body.license_key)
    if not lic:
        return _fail("License key not found")
    if lic["status"] != "active":
        return _fail(f"License key is {lic['status']}, cannot activate")

    ok = activate_license_by_key(body.license_key, body.machine_id)
    log_activation(body.license_key, "activate", body.machine_id, "")
    if ok:
        return _ok({"activated": True})
    return _fail("Activation failed")


@router.post("/licenses/revoke")
def revoke_license_endpoint(body: RevokeRequest, admin=Depends(require_admin)):
    ok = revoke_license(body.license_key)
    log_activation(body.license_key, "deactivate", "", "")
    if ok:
        return _ok({"revoked": True})
    return _fail("License key not found or already revoked")


@router.get("/licenses/list")
def list_all_licenses(status: Optional[str] = Query(None, description="Filter by status: active, revoked, used, all"), admin=Depends(require_admin)):
    if status and status != "all":
        licenses = list_licenses(status)
    else:
        licenses = list_licenses(None)
    return _ok({"licenses": licenses})
