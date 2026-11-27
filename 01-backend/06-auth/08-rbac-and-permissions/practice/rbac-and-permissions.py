"""RBAC and permissions: roles -> permissions, ownership checks, multi-tenant scoping, FastAPI dependency.

Authentication = who are you. Authorization = what may you do. Check permissions (not role names) in code,
and ALWAYS also check the object belongs to the caller's tenant/owner, otherwise any user can read any id (IDOR).

Needs: pip install fastapi httpx      Run:  python rbac-and-permissions.py
"""

from dataclasses import dataclass

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

ROLE_PERMS = {
    "viewer": {"doc:read"},
    "editor": {"doc:read", "doc:write"},
    "admin": {"doc:read", "doc:write", "doc:delete", "user:manage"},
}


@dataclass
class User:
    id: int
    org_id: int
    role: str


USERS = {"t-viewer": User(1, 1, "viewer"), "t-editor": User(2, 1, "editor"),
         "t-admin": User(3, 1, "admin"), "t-other-org-admin": User(4, 2, "admin")}
DOCS = {1: {"id": 1, "org_id": 1, "owner_id": 2, "text": "hello"}}

app = FastAPI()


def current_user(authorization: str = Header(default="")) -> User:        # stand-in for real JWT verification
    user = USERS.get(authorization.removeprefix("Bearer "))
    if not user:
        raise HTTPException(401, "not authenticated")                     # 401 = who are you?
    return user


def require(permission: str):
    def dep(user: User = Depends(current_user)) -> User:
        if permission not in ROLE_PERMS[user.role]:
            raise HTTPException(403, f"missing permission {permission}")  # 403 = I know you, but no
        return user
    return dep


def get_doc_for(user: User, doc_id: int) -> dict:
    doc = DOCS.get(doc_id)
    if not doc or doc["org_id"] != user.org_id:                           # tenant check; 404 hides existence
        raise HTTPException(404, "not found")
    return doc


@app.get("/docs/{doc_id}")
def read_doc(doc_id: int, user: User = Depends(require("doc:read"))):
    return get_doc_for(user, doc_id)


@app.put("/docs/{doc_id}")
def edit_doc(doc_id: int, user: User = Depends(require("doc:write"))):
    return get_doc_for(user, doc_id)


@app.delete("/docs/{doc_id}")
def delete_doc(doc_id: int, user: User = Depends(require("doc:delete"))):
    doc = get_doc_for(user, doc_id)
    DOCS.pop(doc["id"])
    return {"deleted": doc_id}


if __name__ == "__main__":
    c = TestClient(app)

    def call(label, method, path, token=None):
        r = c.request(method, path, headers={"Authorization": f"Bearer {token}"} if token else {})
        print(f"   {label:34} -> {r.status_code}")

    print("1. authentication (401) vs authorization (403) vs tenant isolation (404):")
    call("no token", "GET", "/docs/1")
    call("viewer reads", "GET", "/docs/1", "t-viewer")
    call("viewer tries to edit", "PUT", "/docs/1", "t-viewer")
    call("editor edits", "PUT", "/docs/1", "t-editor")
    call("editor tries to delete", "DELETE", "/docs/1", "t-editor")
    call("admin of ANOTHER org reads doc 1", "GET", "/docs/1", "t-other-org-admin")
    call("admin deletes", "DELETE", "/docs/1", "t-admin")

    print("\nRules: roles map to permissions; code checks permissions | deny by default | check tenant/owner on every")
    print("object lookup (IDOR is the #1 API bug) | 401 vs 403 | put org_id in every query | log denials.")
    print("Grow to ABAC (rules on attributes) or a policy engine (OPA, Cedar, Oso) only when roles stop being enough.")
