import json
import os
import ssl
import urllib.error
import urllib.request

from fastapi import FastAPI, HTTPException

app = FastAPI(
    title="Enterprise Platform API",
    version="1.0.0"
)

NAMESPACE = os.getenv("POD_NAMESPACE", "mohamed-nasser-dev")

TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"
CA_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"


def kubernetes_get(path):
    host = os.environ["KUBERNETES_SERVICE_HOST"]
    port = os.getenv("KUBERNETES_SERVICE_PORT_HTTPS", "443")

    with open(TOKEN_PATH, "r", encoding="utf-8") as token_file:
        token = token_file.read().strip()

    url = f"https://{host}:{port}{path}"

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }
    )

    context = ssl.create_default_context(cafile=CA_PATH)

    try:
        with urllib.request.urlopen(
            request, context=context, timeout=10
        ) as response:
            return json.loads(response.read())

    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Kubernetes API request failed: {exc}"
        )


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/overview")
def overview():
    base = f"/api/v1/namespaces/{NAMESPACE}"

    pods = kubernetes_get(f"{base}/pods")
    deployments = kubernetes_get(
        f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments"
    )
    services = kubernetes_get(f"{base}/services")
    routes = kubernetes_get(
        f"/apis/route.openshift.io/v1/namespaces/{NAMESPACE}/routes"
    )
    metrics = kubernetes_get(
        f"/apis/metrics.k8s.io/v1beta1/namespaces/{NAMESPACE}/pods"
    )

    pod_items = pods.get("items", [])
    deployment_items = deployments.get("items", [])

    metric_map = {
        item["metadata"]["name"]: item
        for item in metrics.get("items", [])
    }

    pod_data = []

    for pod in pod_items:
        metadata = pod.get("metadata", {})
        owners = metadata.get("ownerReferences", [])

        # Include application workload pods managed by Kubernetes controllers.
        workload_kinds = {"ReplicaSet", "StatefulSet", "DaemonSet", "Job"}

        if not any(owner.get("kind") in workload_kinds for owner in owners):
            continue

        name = metadata["name"]
        status = pod.get("status", {})
        metric = metric_map.get(name, {})

        containers = metric.get("containers", [])

        pod_data.append({
            "name": name,
            "phase": status.get("phase", "Unknown"),
            "ready": bool(status.get("containerStatuses")) and all(
                c.get("ready", False)
                for c in status.get("containerStatuses", [])
            ),
            "restarts": sum(
                c.get("restartCount", 0)
                for c in status.get("containerStatuses", [])
            ),
            "metrics": [
                {
                    "container": c.get("name"),
                    "cpu": c.get("usage", {}).get("cpu"),
                    "memory": c.get("usage", {}).get("memory")
                }
                for c in containers
            ]
        })

    deployment_data = [
        {
            "name": item["metadata"]["name"],
            "desired": item.get("spec", {}).get("replicas", 1),
            "ready": item.get("status", {}).get("readyReplicas", 0),
            "available": item.get("status", {}).get(
                "availableReplicas", 0
            )
        }
        for item in deployment_items
    ]

    return {
        "namespace": NAMESPACE,
        "pods": pod_data,
        "deployments": deployment_data,
        "services": [
            item["metadata"]["name"]
            for item in services.get("items", [])
        ],
        "routes": [
            {
                "name": item["metadata"]["name"],
                "host": item.get("spec", {}).get("host"),
                "tls": bool(
                    item.get("spec", {}).get("tls")
                )
            }
            for item in routes.get("items", [])
        ],
        "metrics_timestamp": metrics.get(
            "items", [{}]
        )[0].get("timestamp") if metrics.get("items") else None
    }
