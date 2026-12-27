import hashlib
import hmac
import json
import os
import re
import ssl
import urllib.error
import urllib.request
import uuid

from fastapi import FastAPI, Header, HTTPException, Request

app = FastAPI(
    title="GitHub Webhook Receiver",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

EXPECTED_REPOSITORY = "mohamedgamal546/openshift-enterprise-platform"
EXPECTED_REF = "refs/heads/main"
PIPELINE_NAME = "enterprise-frontend-ci-cd"
REPO_URL = "https://github.com/mohamedgamal546/openshift-enterprise-platform.git"

WEBHOOK_SECRET = os.environ.get("GITHUB_WEBHOOK_SECRET", "")
NAMESPACE = os.environ.get("POD_NAMESPACE", "mohamed-nasser-dev")

TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"

MAX_PAYLOAD_SIZE = 1024 * 1024
SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{40}$")
SIGNATURE_PATTERN = re.compile(r"^sha256=[0-9a-f]{64}$")


@app.get("/health")
def health():
    return {"status": "ok"}


def verify_signature(payload: bytes, signature: str) -> bool:
    if not WEBHOOK_SECRET:
        return False

    if not SIGNATURE_PATTERN.fullmatch(signature):
        return False

    expected = "sha256=" + hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


def validate_delivery_id(delivery_id: str) -> bool:
    if not delivery_id or len(delivery_id) > 64:
        return False

    try:
        parsed = uuid.UUID(delivery_id)
    except (ValueError, AttributeError):
        return False

    return str(parsed) == delivery_id.lower()


def validate_revision(revision) -> bool:
    if not isinstance(revision, str):
        return False

    if not SHA_PATTERN.fullmatch(revision):
        return False

    return revision.lower() != "0" * 40


def create_pipeline_run(revision: str, delivery_id: str) -> dict:
    body = None

    try:
        with open(TOKEN_PATH, "r", encoding="utf-8") as token_file:
            token = token_file.read().strip()

        if not token:
            raise OSError("ServiceAccount token is empty")

        delivery_hash = hashlib.sha256(
            delivery_id.encode("utf-8")
        ).hexdigest()[:24]

        body = {
            "apiVersion": "tekton.dev/v1",
            "kind": "PipelineRun",
            "metadata": {
                "name": f"github-frontend-{delivery_hash}",
                "namespace": NAMESPACE,
                "labels": {
                    "app.kubernetes.io/managed-by": "github-webhook-receiver",
                    "app.kubernetes.io/component": "frontend-ci-cd",
                },
                "annotations": {
                    "webhook.github.com/delivery": delivery_id,
                },
            },
            "spec": {
                "pipelineRef": {"name": PIPELINE_NAME},
                "taskRunTemplate": {
                    "serviceAccountName": "pipeline",
                },
                "params": [
                    {"name": "repo-url", "value": REPO_URL},
                    {"name": "revision", "value": revision},
                ],
                "workspaces": [
                    {"name": "shared-workspace", "emptyDir": {}},
                ],
            },
        }

        api_host = os.environ["KUBERNETES_SERVICE_HOST"]
        api_port = os.environ.get("KUBERNETES_SERVICE_PORT_HTTPS", "443")

        url = (
            f"https://{api_host}:{api_port}"
            f"/apis/tekton.dev/v1/namespaces/{NAMESPACE}/pipelineruns"
        )

        api_request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        ssl_context = ssl.create_default_context(cafile=CA_PATH)

        with urllib.request.urlopen(
            api_request,
            context=ssl_context,
            timeout=15,
        ) as response:
            result = json.loads(response.read().decode("utf-8"))

            return {
                "duplicate": False,
                "name": result.get("metadata", {}).get("name"),
            }

    except urllib.error.HTTPError as exc:
        if exc.code == 409 and body is not None:
            return {
                "duplicate": True,
                "name": body["metadata"]["name"],
            }

        raise HTTPException(
            status_code=502,
            detail=f"Kubernetes API rejected PipelineRun creation (HTTP {exc.code})",
        ) from None

    except (OSError, KeyError, ValueError, urllib.error.URLError):
        raise HTTPException(
            status_code=503,
            detail="Unable to communicate with Kubernetes API",
        ) from None


@app.post("/webhook")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(default=""),
    x_hub_signature_256: str = Header(default=""),
    x_github_delivery: str = Header(default=""),
):
    # Reject oversized requests before reading the complete body.
    content_length = request.headers.get("content-length")

    if content_length:
        try:
            declared_size = int(content_length)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid Content-Length",
            ) from None

        if declared_size < 0:
            raise HTTPException(status_code=400, detail="Invalid Content-Length")

        if declared_size > MAX_PAYLOAD_SIZE:
            raise HTTPException(status_code=413, detail="Payload too large")

    # Enforce the limit while streaming, including requests without Content-Length.
    chunks = []
    total_size = 0

    async for chunk in request.stream():
        total_size += len(chunk)

        if total_size > MAX_PAYLOAD_SIZE:
            raise HTTPException(status_code=413, detail="Payload too large")

        chunks.append(chunk)

    payload = b"".join(chunks)

    # Authenticate the raw body before parsing any JSON.
    if not verify_signature(payload, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    if x_github_event != "push":
        return {"status": "ignored", "reason": "unsupported event"}

    try:
        event = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from None

    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid event structure")

    repository_data = event.get("repository")

    if not isinstance(repository_data, dict):
        raise HTTPException(status_code=400, detail="Invalid repository data")

    repository = repository_data.get("full_name")
    ref = event.get("ref")
    revision = event.get("after")

    if repository != EXPECTED_REPOSITORY:
        raise HTTPException(status_code=403, detail="Repository not allowed")

    if ref != EXPECTED_REF:
        return {"status": "ignored", "reason": "branch is not main"}

    if not validate_revision(revision):
        raise HTTPException(status_code=400, detail="Invalid commit SHA")

    if not validate_delivery_id(x_github_delivery):
        raise HTTPException(status_code=400, detail="Invalid delivery ID")

    normalized_revision = revision.lower()

    pipeline_run = create_pipeline_run(
        normalized_revision,
        x_github_delivery,
    )

    return {
        "status": "duplicate" if pipeline_run["duplicate"] else "accepted",
        "pipelineRun": pipeline_run["name"],
        "revision": normalized_revision,
    }
