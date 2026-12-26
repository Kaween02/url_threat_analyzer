def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_signup_login_and_me(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "  Alice  ",
            "email": "Alice@Example.com",
            "password": "a-long-password",
        },
    )
    assert signup.status_code == 201
    data = signup.json()
    assert data["user"]["name"] == "Alice"
    assert data["user"]["email"] == "alice@example.com"
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "a-long-password"},
    )
    assert login.status_code == 200


def test_duplicate_email_is_rejected(client, auth_headers):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Other",
            "email": "user@example.com",
            "password": "another-password",
        },
    )
    assert response.status_code == 409


def test_wrong_password_is_rejected(client, auth_headers):
    response = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_blank_name_is_rejected(client):
    response = client.post(
        "/api/auth/signup",
        json={"name": "  ", "email": "blank@example.com", "password": "a-long-password"},
    )
    assert response.status_code == 422


def test_scans_require_auth(client):
    assert client.get("/api/scans").status_code == 401
    assert client.post("/api/scans", json={"url": "example.com"}).status_code == 401


def test_scan_lifecycle(client, auth_headers):
    created = client.post(
        "/api/scans", json={"url": "http://192.168.0.1/login"}, headers=auth_headers
    )
    assert created.status_code == 201
    scan = created.json()
    assert scan["risk"] == "High Risk"
    assert isinstance(scan["indicators"], list)

    listing = client.get("/api/scans", headers=auth_headers)
    assert listing.status_code == 200
    assert any(item["id"] == scan["id"] for item in listing.json())

    stats = client.get("/api/scans/stats", headers=auth_headers)
    assert stats.status_code == 200
    body = stats.json()
    assert body["total"] >= 1
    assert body["high_risk"] >= 1

    deleted = client.delete(f"/api/scans/{scan['id']}", headers=auth_headers)
    assert deleted.status_code == 204

    cleared = client.delete("/api/scans", headers=auth_headers)
    assert cleared.status_code == 204
    assert client.get("/api/scans", headers=auth_headers).json() == []


def test_invalid_url_returns_readable_message(client, auth_headers):
    response = client.post(
        "/api/scans", json={"url": "https://bad host/x"}, headers=auth_headers
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_scan_pagination(client, auth_headers):
    for index in range(3):
        client.post(
            "/api/scans",
            json={"url": f"https://example.com/{index}"},
            headers=auth_headers,
        )
    page = client.get("/api/scans?limit=2&offset=0", headers=auth_headers).json()
    assert len(page) == 2
