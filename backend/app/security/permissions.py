"""Role-based access control using permission_group metadata."""

from __future__ import annotations

from fastapi import Header, HTTPException

from app.config import get_settings


def validate_permission_group(permission_group: str) -> str:
    cfg = get_settings()
    allowed = cfg.permission_groups
    if permission_group not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Permission group '{permission_group}' is not allowed",
        )
    return permission_group


def get_permission_group(
    x_permission_group: str | None = Header(default=None, alias="X-Permission-Group"),
) -> str:
    cfg = get_settings()
    group = x_permission_group or cfg.default_permission_group
    return validate_permission_group(group)


def get_user_id(x_user_id: str | None = Header(default=None, alias="X-User-Id")) -> str | None:
    return x_user_id
