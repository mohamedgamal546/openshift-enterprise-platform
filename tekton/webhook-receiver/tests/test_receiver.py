import hashlib
import hmac
import json
import sys
from pathlib import Path
from unittest.mock import patch
import uuid

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import receiver


TEST_SECRET = "test-webhook-secret-for-unit-tests"
VALID_DELIVERY = str(uuid.uuid4())
VALID_SHA = "a" * 40

client = TestClient(receiver.app)


@pytest.fixture(autouse=True)
def configure_receiver():
    receiver.WEBHOOK_SECRET = TEST_SECRET


def sign_payload(payload: bytes) -> str:
    digest = hmac.new(
        TEST_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


def make_payload(
    revision=VALID_SHA,
    repository="mohamedgamal546/openshift-enterprise-platform",
    ref="refs/heads/main",
):
    return {
        "repository": {"full_name": repository},
        "ref": ref,
        "after": revision,
    }


def send_webhook(
    payload,
    *,
    event="push",
    delivery=VALID_DELIVERY,
    signature=None,
):
    body = (
        payload
        if isinstance(payload, bytes)
        else json.dumps(payload).encode("utf-8")
    )

    headers = {
        "X-GitHub-Event": event,
        "X-GitHub-Delivery": delivery,
        "X-Hub-Signature-256": signature or sign_payload(body),
        "Content-Type": "application/json",
    }

    return client.post("/webhook", content=body, headers=headers)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_valid_push_is_accepted():
    with patch.object(
        receiver,
        "create_pipeline_run",
        return_value={"duplicate": False, "name": "github-frontend-test"},
    ) as create_run:
        response = send_webhook(make_payload())

    assert response.status_code == 200
    assert response.json()["status"] == "accepted"
    assert response.json()["revision"] == VALID_SHA
    create_run.assert_called_once_with(VALID_SHA, VALID_DELIVERY)


def test_duplicate_delivery_is_reported():
    with patch.object(
        receiver,
        "create_pipeline_run",
        return_value={"duplicate": True, "name": "github-frontend-test"},
    ):
        response = send_webhook(make_payload())

    assert response.status_code == 200
    assert response.json()["status"] == "duplicate"


def test_invalid_signature_is_rejected():
    response = send_webhook(
        make_payload(),
        signature="sha256=" + ("0" * 64),
    )

    assert response.status_code == 401


def test_oversized_payload_is_rejected():
    response = client.post(
        "/webhook",
        content=b"",
        headers={
            "Content-Length": str(receiver.MAX_PAYLOAD_SIZE + 1),
            "X-GitHub-Event": "push",
        },
    )

    assert response.status_code == 413


def test_invalid_json_is_rejected():
    response = send_webhook(b"{invalid-json")

    assert response.status_code == 400


@pytest.mark.parametrize("payload", [
    [],
    "string",
    None,
    123,
])
def test_non_object_json_is_rejected(payload):
    response = send_webhook(payload)

    assert response.status_code == 400


@pytest.mark.parametrize("repository", [
    None,
    "not-an-object",
    [],
])
def test_invalid_repository_structure_is_rejected(repository):
    payload = {
        "repository": repository,
        "ref": "refs/heads/main",
        "after": VALID_SHA,
    }

    response = send_webhook(payload)

    assert response.status_code == 400


def test_unauthorized_repository_is_rejected():
    response = send_webhook(
        make_payload(repository="someone-else/another-repo")
    )

    assert response.status_code == 403


def test_non_main_branch_is_ignored():
    response = send_webhook(
        make_payload(ref="refs/heads/develop")
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ignored"


@pytest.mark.parametrize("revision", [
    None,
    "",
    "invalid",
    "a" * 39,
    "a" * 41,
    "0" * 40,
    "g" * 40,
])
def test_invalid_commit_sha_is_rejected(revision):
    response = send_webhook(make_payload(revision=revision))

    assert response.status_code == 400


def test_uppercase_valid_sha_is_normalized():
    revision = "A" * 40

    with patch.object(
        receiver,
        "create_pipeline_run",
        return_value={"duplicate": False, "name": "github-frontend-test"},
    ) as create_run:
        response = send_webhook(make_payload(revision=revision))

    assert response.status_code == 200
    assert response.json()["revision"] == "a" * 40
    create_run.assert_called_once_with("a" * 40, VALID_DELIVERY)


@pytest.mark.parametrize("delivery", [
    "",
    "not-a-uuid",
    "12345678",
    "x" * 65,
])
def test_invalid_delivery_id_is_rejected(delivery):
    response = send_webhook(
        make_payload(),
        delivery=delivery,
    )

    assert response.status_code == 400


def test_unsupported_event_is_ignored():
    response = send_webhook(
        make_payload(),
        event="issues",
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ignored"


def test_nonzero_sha_with_uppercase_hex_is_valid():
    revision = "0" * 39 + "A"

    with patch.object(
        receiver,
        "create_pipeline_run",
        return_value={"duplicate": False, "name": "github-frontend-test"},
    ) as create_run:
        response = send_webhook(make_payload(revision=revision))

    assert response.status_code == 200
    assert response.json()["revision"] == revision.lower()
    create_run.assert_called_once_with(revision.lower(), VALID_DELIVERY)
