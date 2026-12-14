"""CORS: only the configured frontend origin may call the API from a browser."""

from fastapi.testclient import TestClient

ALLOWED = "http://localhost:5173"  # default CORS_ORIGINS


def _preflight(client: TestClient, origin: str) -> "object":
    # Browsers send this OPTIONS request before a cross-origin call with an auth header.
    return client.options(
        "/me",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )


def test_allowed_origin_passes_preflight(client: TestClient) -> None:
    response = _preflight(client, ALLOWED)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED
    assert "authorization" in response.headers["access-control-allow-headers"].lower()


def test_unknown_origin_is_refused(client: TestClient) -> None:
    response = _preflight(client, "https://evil.example.com")
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_simple_request_from_unknown_origin_gets_no_cors_header(client: TestClient) -> None:
    # The server still answers, but without the header the browser hides the response.
    response = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_credentials_are_not_allowed(client: TestClient) -> None:
    # We use bearer tokens, not cookies, so the browser should never send cookies cross-site.
    response = _preflight(client, ALLOWED)
    assert "access-control-allow-credentials" not in response.headers


def test_unused_methods_are_not_allowed(client: TestClient) -> None:
    response = client.options(
        "/me", headers={"Origin": ALLOWED, "Access-Control-Request-Method": "PUT"}
    )
    assert response.status_code == 400
