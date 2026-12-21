"""Role → permission matrix (docs/ADMIN.md section 2). Checked on the server for every request."""

ALL = "*"

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "owner": {ALL},
    "sales": {
        "leads:read",
        "leads:write",
        "clients:read",
        "clients:write",
        "catalogue:read",
    },
    # Delivery sees leads only once projects exist and a lead is linked to a project they are on (phase 3).
    "delivery": {
        "clients:read",
        "catalogue:read",
    },
}

# Owner-only permissions, listed so the UI and tests can refer to them by name.
OWNER_ONLY = {
    "catalogue:write",
    "users:manage",
    "audit:read",
    "export",
    "settings:write",
    "records:restore",
}


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return ALL in perms or permission in perms


def permissions_for(role: str) -> list[str]:
    perms = ROLE_PERMISSIONS.get(role, set())
    if ALL in perms:
        every = set().union(*ROLE_PERMISSIONS.values()) | OWNER_ONLY
        every.discard(ALL)
        return sorted(every)
    return sorted(perms)
