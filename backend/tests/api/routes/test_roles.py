import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.models import User, UserCreate, UserRole, UserUpdate
from tests.utils.user import user_authentication_headers
from tests.utils.utils import random_email, random_lower_string

API = settings.API_V1_STR


def make_user(
    client: TestClient, db: Session, role: UserRole
) -> tuple[uuid.UUID, dict[str, str]]:
    email, password = random_email(), random_lower_string()
    user = crud.create_user(
        session=db, user_create=UserCreate(email=email, password=password, role=role)
    )
    headers = user_authentication_headers(client=client, email=email, password=password)
    return user.id, headers


@pytest.fixture
def users(client: TestClient, db: Session) -> dict[UserRole, dict[str, str]]:
    return {role: make_user(client, db, role)[1] for role in UserRole}


MATRIX = [
    ("GET", "/users/", {UserRole.admin, UserRole.manager}),
    ("GET", "/users/{other}", {UserRole.admin, UserRole.manager}),
    ("GET", "/metrics/", {UserRole.admin, UserRole.manager}),
    ("POST", "/users/", {UserRole.admin}),
    ("PATCH", "/users/{other}", {UserRole.admin}),
    ("DELETE", "/users/{other}", {UserRole.admin}),
]


@pytest.mark.parametrize("method,path,allowed", MATRIX)
def test_access_matrix(
    client: TestClient,
    db: Session,
    users: dict[UserRole, dict[str, str]],
    method: str,
    path: str,
    allowed: set[UserRole],
) -> None:
    for role, headers in users.items():
        other_id, _ = make_user(client, db, UserRole.member)
        body = None
        if method == "POST":
            body = {"email": random_email(), "password": random_lower_string()}
        elif method == "PATCH":
            body = {"full_name": "x"}
        r = client.request(
            method, f"{API}{path.format(other=other_id)}", headers=headers, json=body
        )
        if role in allowed:
            assert r.status_code == 200, (role, r.status_code, r.text)
            assert isinstance(r.json(), dict)
        else:
            assert r.status_code == 403, (role, r.status_code, r.text)


def test_unauthenticated_is_rejected(client: TestClient) -> None:
    assert client.get(f"{API}/users/").status_code == 401
    assert client.get(f"{API}/metrics/").status_code == 401


def test_everyone_can_read_and_update_own_profile(
    client: TestClient, users: dict[UserRole, dict[str, str]]
) -> None:
    for role, headers in users.items():
        me = client.get(f"{API}/users/me", headers=headers)
        assert me.status_code == 200 and me.json()["role"] == role.value
        r = client.patch(f"{API}/users/me", headers=headers, json={"full_name": "N"})
        assert r.status_code == 200


def test_manager_cannot_change_access(
    client: TestClient, db: Session, users: dict[UserRole, dict[str, str]]
) -> None:
    target_id, _ = make_user(client, db, UserRole.member)
    r = client.patch(
        f"{API}/users/{target_id}",
        headers=users[UserRole.manager],
        json={"role": "admin", "is_active": False},
    )
    assert r.status_code == 403
    db.expire_all()
    user = db.get(User, target_id)
    assert user and user.role == UserRole.member and user.is_active


def test_member_cannot_escalate_via_profile_update(
    client: TestClient, users: dict[UserRole, dict[str, str]]
) -> None:
    headers = users[UserRole.member]
    client.patch(
        f"{API}/users/me", headers=headers, json={"role": "admin", "is_active": True}
    )
    me = client.get(f"{API}/users/me", headers=headers).json()
    assert me["role"] == "member"


def test_signup_cannot_choose_role(client: TestClient) -> None:
    r = client.post(
        f"{API}/users/signup",
        json={
            "email": random_email(),
            "password": random_lower_string(),
            "role": "admin",
        },
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"


def test_demoted_admin_loses_access_with_existing_token(
    client: TestClient, db: Session
) -> None:
    admin_id, headers = make_user(client, db, UserRole.admin)
    assert client.get(f"{API}/users/", headers=headers).status_code == 200

    user = db.get(User, admin_id)
    assert user
    crud.update_user(session=db, db_user=user, user_in=UserUpdate(role=UserRole.member))

    assert client.get(f"{API}/users/", headers=headers).status_code == 403
    assert client.get(f"{API}/users/me", headers=headers).json()["role"] == "member"


def test_deactivated_user_loses_access_with_existing_token(
    client: TestClient, db: Session, users: dict[UserRole, dict[str, str]]
) -> None:
    admin_headers = users[UserRole.admin]
    target_id, target_headers = make_user(client, db, UserRole.manager)
    assert client.get(f"{API}/users/", headers=target_headers).status_code == 200

    r = client.patch(
        f"{API}/users/{target_id}", headers=admin_headers, json={"is_active": False}
    )
    assert r.status_code == 200
    assert client.get(f"{API}/users/me", headers=target_headers).status_code == 401
    assert client.get(f"{API}/users/", headers=target_headers).status_code == 401


def test_admin_cannot_remove_own_access(client: TestClient, db: Session) -> None:
    admin_id, headers = make_user(client, db, UserRole.admin)
    for body in ({"role": "manager"}, {"role": "member"}, {"is_active": False}):
        r = client.patch(f"{API}/users/{admin_id}", headers=headers, json=body)
        assert r.status_code == 403, body
    r = client.patch(f"{API}/users/{admin_id}", headers=headers, json={"role": "admin"})
    assert r.status_code == 200


def test_null_role_does_not_break_user(
    client: TestClient, db: Session, users: dict[UserRole, dict[str, str]]
) -> None:
    target_id, _ = make_user(client, db, UserRole.member)
    r = client.patch(
        f"{API}/users/{target_id}",
        headers=users[UserRole.admin],
        json={"role": None, "is_active": None},
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member" and r.json()["is_active"] is True


def test_invalid_role_rejected(
    client: TestClient, users: dict[UserRole, dict[str, str]]
) -> None:
    r = client.post(
        f"{API}/users/",
        headers=users[UserRole.admin],
        json={
            "email": random_email(),
            "password": random_lower_string(),
            "role": "superuser",
        },
    )
    assert r.status_code == 422


def test_metrics_counts(
    client: TestClient, users: dict[UserRole, dict[str, str]]
) -> None:
    r = client.get(f"{API}/metrics/", headers=users[UserRole.manager])
    assert r.status_code == 200
    data = r.json()
    assert data["total_users"] == sum(data["users_by_role"].values())
    assert set(data["users_by_role"]) == {"admin", "manager", "member"}


def test_parallel_role_changes_leave_an_active_admin(
    client: TestClient, db: Session
) -> None:
    first_id, first_headers = make_user(client, db, UserRole.admin)
    second_id, second_headers = make_user(client, db, UserRole.admin)
    start = Barrier(2, timeout=5)

    def demote(target: uuid.UUID, headers: dict[str, str]) -> int:
        start.wait()
        response = client.patch(
            f"{API}/users/{target}", headers=headers, json={"role": "member"}
        )
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(demote, second_id, first_headers)
        second = executor.submit(demote, first_id, second_headers)
        assert sorted([first.result(timeout=10), second.result(timeout=10)]) == [
            200,
            403,
        ]

    db.expire_all()
    actors = [db.get(User, first_id), db.get(User, second_id)]
    assert (
        sum(
            user is not None and user.is_active and user.role == UserRole.admin
            for user in actors
        )
        == 1
    )


def test_access_patch_conflicts_with_a_stale_snapshot(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    target_id, _ = make_user(client, db, UserRole.manager)
    path = f"{API}/users/{target_id}"
    response = client.patch(
        path, headers=superuser_token_headers, json={"is_active": False}
    )
    assert response.status_code == 200
    response = client.patch(
        path,
        headers=superuser_token_headers,
        json={
            "is_active": True,
            "expected_access": {"role": "manager", "is_active": True},
        },
    )
    assert response.status_code == 409
    response = client.get(path, headers=superuser_token_headers)
    assert response.json()["is_active"] is False


def test_user_list_pages_and_bounds(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    make_user(client, db, UserRole.member)
    make_user(client, db, UserRole.member)
    url = f"{API}/users/"
    first = client.get(url, headers=superuser_token_headers, params={"limit": 1})
    second = client.get(
        url, headers=superuser_token_headers, params={"skip": 1, "limit": 1}
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["count"] == second.json()["count"]
    assert len(first.json()["data"]) == len(second.json()["data"]) == 1
    assert first.json()["data"][0]["id"] != second.json()["data"][0]["id"]
    for params in ({"skip": -1}, {"limit": 0}, {"limit": 101}):
        assert (
            client.get(url, headers=superuser_token_headers, params=params).status_code
            == 422
        )


def test_required_fields_cannot_be_set_to_null(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    target_id, member_headers = make_user(client, db, UserRole.member)
    for field in ("email", "password"):
        response = client.patch(
            f"{API}/users/{target_id}",
            headers=superuser_token_headers,
            json={field: None},
        )
        assert response.status_code == 422
    response = client.patch(
        f"{API}/users/me", headers=member_headers, json={"email": None}
    )
    assert response.status_code == 422


def test_parallel_signup_creates_one_account(client: TestClient, db: Session) -> None:
    email = random_email()
    body = {"email": email, "password": random_lower_string()}
    start = Barrier(2, timeout=5)

    def register() -> int:
        start.wait()
        return client.post(f"{API}/users/signup", json=body).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(register)
        second = executor.submit(register)
        assert sorted([first.result(timeout=10), second.result(timeout=10)]) == [
            200,
            400,
        ]

    user = crud.get_user_by_email(session=db, email=email)
    assert user is not None and user.role == UserRole.member
