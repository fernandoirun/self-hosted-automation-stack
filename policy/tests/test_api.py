import pytest
from fastapi.testclient import TestClient

from policy_service import api

TOKEN = "t" * 32
AUTH = {"Authorization": f"Bearer {TOKEN}"}
ENQUIRY = {"name": "Ana", "email": "ana@example.com", "message": "How much is a new panel?"}


@pytest.fixture
def client():
    return TestClient(api.create_app(TOKEN))


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}])
@pytest.mark.parametrize("path", ["/v1/enquiries", "/v1/drafts/check"])
def test_without_the_token_there_is_no_answer(client, path, headers):
    assert client.post(path, json=ENQUIRY, headers=headers).status_code == 401


def test_an_enquiry_comes_back_with_a_category_and_a_reply(client):
    answer = client.post("/v1/enquiries", json=ENQUIRY, headers=AUTH).json()
    assert answer["accepted"] is True
    assert answer["category"] == "quote"
    assert answer["default_reply"]["body"].startswith("Hello Ana,")


def test_a_refused_draft_says_why_and_is_counted(client):
    draft = {
        "author": "model",
        "enquiry_email": "ana@example.com",
        "to": "ana@example.com",
        "subject": "Quote",
        "body": "A new panel costs 450 € and we can start tomorrow morning.",
    }
    assert client.post("/v1/drafts/check", json=draft, headers=AUTH).json() == {"allowed": False, "reasons": ["price"]}
    assert 'policy_refusals_total{author="model",reason="price"} 1.0' in client.get("/metrics").text


def test_a_field_nobody_expects_is_an_error_not_a_surprise(client):
    draft = {"author": "model", "enquiry_email": "a@b.co", "to": "a@b.co", "subject": "s", "body": "b", "bcc": "x@y.co"}
    assert client.post("/v1/drafts/check", json=draft, headers=AUTH).status_code == 422


def test_a_flood_is_cut_short(client):
    codes = [client.post("/v1/enquiries", json=ENQUIRY, headers=AUTH).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60
    assert codes[60] == 429


def test_a_short_token_is_refused_at_start(tmp_path, monkeypatch):
    path = tmp_path / "token"
    path.write_text("short")
    monkeypatch.setenv("POLICY_TOKEN_FILE", str(path))
    with pytest.raises(RuntimeError):
        api.app()
