# GitHub Webhook CI/CD Integration

## Architecture

GitHub Push Event
    |
    v
OpenShift Route (HTTPS)
    |
    v
FastAPI Webhook Receiver
    |
    |-- HMAC SHA-256 signature validation
    |-- Repository and branch validation
    |-- Commit SHA validation
    |-- Delivery deduplication
    |
    v
Kubernetes API
    |
    v
Tekton PipelineRun
    |
    |-- Clone requested commit
    |-- Build frontend image
    |-- Deploy updated image
    |
    v
Enterprise Dashboard

## Security

- Dedicated `github-webhook` ServiceAccount.
- Permission limited to creating PipelineRuns.
- GitHub webhook signature verification.
- Webhook secret stored in an OpenShift Secret.
- HTTPS Route with edge TLS termination.
- No credentials committed to Git.
