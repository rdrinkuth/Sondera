"""GET /me and POST /me (profile setup)."""

import uuid

from fastapi.testclient import TestClient

from tests.conftest import make_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create(client: TestClient, token: str, **body: object) -> "object":
    payload = {"username": "ryan_d", "display_name": "Ryan", **body}
    return client.post("/me", headers=_auth(token), json=payload)


def test_create_profile_then_read_it(client: TestClient) -> None:
    user_id = str(uuid.uuid4())
    token = make_token(sub=user_id, email="ryan@example.com")

    created = _create(client, token)
    assert created.status_code == 201
    body = created.json()
    assert body["id"] == user_id
    assert body["email"] == "ryan@example.com"  # from the token, not the request
    assert body["username"] == "ryan_d"
    assert body["display_name"] == "Ryan"

    fetched = client.get("/me", headers=_auth(token))
    assert fetched.status_code == 200
    assert fetched.json() == body


def test_create_requires_auth(client: TestClient) -> None:
    response = client.post("/me", json={"username": "ryan_d", "display_name": "Ryan"})
    assert response.status_code == 401


def test_cannot_set_id_or_email_in_body(client: TestClient) -> None:
    """Identity must come only from the verified token."""
    token = make_token()
    assert _create(client, token, id=str(uuid.uuid4())).status_code == 422
    assert _create(client, token, email="victim@example.com").status_code == 422


def test_username_is_normalized(client: TestClient) -> None:
    response = _create(client, make_token(), username="  Ryan_D  ")
    assert response.status_code == 201
    assert response.json()["username"] == "ryan_d"


def test_invalid_usernames_are_rejected(client: TestClient) -> None:
    token = make_token()
    for bad in ["ab", "has space", "semi;colon", "x" * 31, "émile", ""]:
        assert _create(client, token, username=bad).status_code == 422, bad


def test_invalid_display_names_are_rejected(client: TestClient) -> None:
    token = make_token()
    for bad in ["", "   ", "x" * 51, "bad\x00name", "new\nline"]:
        assert _create(client, token, display_name=bad).status_code == 422, repr(bad)


def test_display_name_is_trimmed(client: TestClient) -> None:
    response = _create(client, make_token(), display_name="  Ryan D  ")
    assert response.json()["display_name"] == "Ryan D"


def test_second_profile_for_same_user_is_409(client: TestClient) -> None:
    token = make_token()
    assert _create(client, token).status_code == 201
    response = _create(client, token, username="another_name")
    assert response.status_code == 409
    assert response.json() == {"detail": "Profile already exists"}


def test_taken_username_is_409(client: TestClient) -> None:
    assert _create(client, make_token(email="a@example.com")).status_code == 201
    response = _create(client, make_token(email="b@example.com"))
    assert response.status_code == 409
    assert response.json() == {"detail": "Username is taken"}


def test_token_without_email_cannot_create_profile(client: TestClient) -> None:
    response = _create(client, make_token(email=None))  # type: ignore[arg-type]
    assert response.status_code == 400
