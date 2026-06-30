import pytest
from fastapi import HTTPException

from app.security.permissions import validate_permission_group


def test_validate_permission_group_allows_known_group():
    assert validate_permission_group("qa-team") == "qa-team"


def test_validate_permission_group_rejects_unknown():
    with pytest.raises(HTTPException) as exc:
        validate_permission_group("unknown")
    assert exc.value.status_code == 403
