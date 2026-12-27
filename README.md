# Enterprise OpenShift Platform
### DevSecOps | Platform Engineering | Automated CI/CD

![Project Overview](docs/images/00-enterprise-openshift-platform-overview.png)

A hands-on Platform Engineering portfolio project built on **Red Hat OpenShift Developer Sandbox**.

This project combines a live enterprise dashboard, Kubernetes API integration, resource observability, automated frontend builds and deployments with Tekton, and a secured GitHub webhook integration.

It demonstrates practical OpenShift administration, application deployment, automation, RBAC, container security, and CI/CD engineering in a project-scoped environment.

---

## Architecture

![Enterprise OpenShift Platform Architecture](docs/images/00-enterprise-openshift-platform-architecture.png)

### Automated CI/CD Workflow

1. A developer pushes a change to the GitHub `main` branch.
2. GitHub sends a signed push webhook to the FastAPI webhook receiver.
3. The receiver validates the HMAC SHA-256 signature, repository, branch, delivery ID, and commit SHA.
4. The receiver creates a Tekton PipelineRun using its restricted ServiceAccount.
5. Tekton checks out and verifies the requested commit.
6. OpenShift BuildConfig builds the frontend image and pushes it to the internal image registry.
7. The deployment task updates the dashboard Deployment to the newly built image digest and waits for rollout completion.
8. The dashboard retrieves live platform and resource information through its backend API.

---

## Key Features

### 1. OpenShift Platform Deployment

- Red Hat OpenShift Developer Sandbox.
- Kubernetes Deployments, Pods, and Services.
- OpenShift Routes with edge TLS termination.
- Internal OpenShift image registry integration.
- ConfigMaps and Secrets for application configuration.
- Project-scoped resource and permission management.

### 2. Live Enterprise Dashboard

A web-based dashboard providing visibility into the deployed platform.

- Running Pod count and workload status.
- Ready Deployment replicas.
- Service and HTTPS Route visibility.
- Individual Pod CPU and memory usage.
- Aggregate resource utilization.
- Deployment health and application status.
- Automatic dashboard data refresh.

**Frontend**
- Apache HTTP Server using Red Hat UBI 9 HTTPD 24.
- Responsive HTML, CSS, and JavaScript interface.
- Reverse proxy for backend API requests.
- Two frontend replicas.

**Backend**
- Python and FastAPI.
- Kubernetes API integration using mounted ServiceAccount credentials.
- Pod, Deployment, Service, and OpenShift Route discovery.
- Pod resource metrics through the Kubernetes Metrics API.
- Read-only, project-scoped RBAC permissions.

### 3. Automated CI/CD with Tekton

The project implements an automated frontend CI/CD pipeline.

- Git source checkout using the requested commit SHA.
- Commit verification before building.
- OpenShift BuildConfig-based image build.
- Image publication to the internal OpenShift registry.
- Deployment image update using the newly built image digest.
- Automated rollout verification.

| Pipeline Task | Responsibility |
|---|---|
| `build-frontend` | Check out source, verify revision, and start the OpenShift build |
| `deploy-frontend` | Retrieve the built image digest, update the Deployment, and verify rollout |

### 4. Secured GitHub Webhook Integration

A custom FastAPI webhook receiver connects GitHub pushes to Tekton.

Security and reliability controls:

- HMAC SHA-256 webhook signature verification.
- Constant-time signature comparison.
- Repository and branch validation.
- Commit SHA format validation.
- Canonical GitHub delivery ID validation.
- Request payload size limit.
- Duplicate delivery protection through deterministic PipelineRun naming.
- Kubernetes ServiceAccount authentication.
- Restricted permission to create PipelineRuns.
- Webhook secret stored in an OpenShift Secret.
- No credentials committed to the Git repository.

Detailed documentation:

[GitHub Webhook CI/CD Documentation](docs/github-webhook-ci-cd.md)

### 5. Container and Workload Security

The webhook receiver Deployment applies:

- Non-root execution.
- Privilege escalation disabled.
- All Linux capabilities dropped.
- RuntimeDefault seccomp profile.
- Dedicated ServiceAccount.
- Least-privilege Role and RoleBinding.

### 6. Automated Testing

The webhook receiver includes a pytest test suite covering signature verification, request validation, delivery handling, and PipelineRun creation behavior.

**Latest verified result: 29 tests passed.**

---

## Technology Stack

| Area | Technologies |
|---|---|
| Container Platform | Red Hat OpenShift, Kubernetes |
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Web Server | Apache HTTP Server, UBI 9 |
| CI/CD | Tekton Pipelines |
| Build and Image Management | OpenShift BuildConfig, ImageStreams, Internal Registry |
| Source Control | Git, GitHub |
| Webhook Integration | GitHub Webhooks, HMAC SHA-256 |
| API Integration | Kubernetes API, OpenShift API, Pod Metrics API |
| Security | RBAC, ServiceAccounts, OpenShift Secrets, non-root containers |
| Testing | pytest, HTTPX |

---

## Deployment Overview

| Component | Deployment | Replicas |
|---|---|---:|
| Enterprise Dashboard | `enterprise-dashboard` | 2 |
| Dashboard Backend | `dashboard-backend` | 1 |
| GitHub Webhook Receiver | `github-webhook-receiver` | 1 |

The dashboard is exposed through an OpenShift HTTPS Route. The backend and webhook receiver are accessed through their respective Services; the webhook receiver also has an HTTPS Route.

This project runs in OpenShift Developer Sandbox and is a practical portfolio lab, not a claim of production deployment.

---

## Screenshots and Implementation Evidence

### OpenShift Environment

![OpenShift Project Overview](docs/images/01-openshift-project-overview.png)

![Live Platform Dashboard](docs/images/02-live-platform-dashboard.png)

![Dashboard Deployment Prerequisites](docs/images/03-dashboard-deployment-prerequisites.png)

![OpenShift Dashboard Deployment](docs/images/04-dashboard-openshift-deployment.png)

![Dashboard HTTPS Route](docs/images/05-dashboard-https-route.png)

### Dashboard and Backend

![Enterprise Dashboard Overview](docs/images/06-enterprise-dashboard-overview.png)

![Dashboard Backend API](docs/images/07-dashboard-backend-api.png)

![Public Dashboard](docs/images/08-public-dashboard-live.png)

![OpenShift CLI Authentication](docs/images/09-openshift-cli-authentication.png)

![OpenShift Project Details](docs/images/10-openshift-project-details.png)

![Live Resource Utilization](docs/images/11-live-resource-utilization.png)

![Dashboard Verification](docs/images/12-dashboard-verification-terminal.png)

### Tekton CI/CD

![Tekton Pipeline Overview](docs/images/12-tekton-pipeline-overview.png)

![Successful PipelineRun](docs/images/13.1-tekton-successful-pipelinerun.png)

![Pipeline Execution Evidence](docs/images/13.2-tekton-successful-pipelinerun.png)

### GitHub Webhook and Security

![GitHub Webhook Delivery](docs/images/14-github-webhook-delivery.png)

![Webhook Security Configuration](docs/images/15-webhook-security-configuration.png)

![Webhook Least Privilege RBAC](docs/images/16-webhook-rbac-least-privilege.png)

![Webhook Unit Tests](docs/images/17-webhook-unit-tests.png)

### Final Platform Verification

![Final Platform Health](docs/images/18.1-final-platform-health.png)

![Final Platform Verification](docs/images/18.2-final-platform-health.png)

![Final Deployment Status](docs/images/18.3-final-platform-health.png)

---

## Repository Structure

```text
openshift-enterprise-platform/
├── backend/
│   ├── app.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── manifests/
│       ├── deployment.yaml
│       ├── rbac.yaml
│       └── service.yaml
├── frontend/
│   ├── Dockerfile
│   ├── index.html
│   └── dashboard-proxy.conf
├── dashboard/
│   └── index.html
├── manifests/
│   └── dashboard.yaml
├── tekton/
│   ├── pipeline.yaml
│   ├── tasks.yaml
│   ├── runs/
│   │   └── frontend-pipelinerun.yaml
│   └── webhook-receiver/
│       ├── receiver.py
│       ├── Dockerfile
│       ├── deployment.yaml
│       ├── rbac.yaml
│       ├── requirements.txt
│       ├── requirements-dev.txt
│       └── tests/
│           └── test_receiver.py
├── docs/
│   ├── github-webhook-ci-cd.md
│   └── images/
│       ├── 00-enterprise-openshift-platform-overview.png
│       ├── 00-enterprise-openshift-platform-architecture.png
│       └── ...
├── .gitignore
└── README.md
```

---

## Running the Webhook Receiver Tests

```bash
python3 -m venv .venv
source .venv/bin/activate

pip install -r tekton/webhook-receiver/requirements-dev.txt

python -m pytest -v tekton/webhook-receiver/tests/
```

The latest verified test run completed with 29 passing tests.

---

## Engineering Practices Demonstrated

- Declarative Kubernetes and OpenShift manifests.
- Separation of frontend, backend, and webhook responsibilities.
- Automated image build and deployment workflows.
- Commit-level source verification.
- Least-privilege RBAC.
- Secure webhook authentication and validation.
- Container security hardening.
- Runtime health and resource visibility.
- Automated testing and implementation documentation.

---

## Project Status

**Implemented and verified in OpenShift Developer Sandbox.**

The GitHub push-to-deployment workflow completed successfully, including webhook validation, Tekton PipelineRun execution, frontend image build, image digest deployment, and rollout verification.

---

## Author

**Mohamed Gamal Nasser**

Linux Systems & Cloud Engineer | DevOps | Platform Engineering

- GitHub: [mohamedgamal546](https://github.com/mohamedgamal546)
- LinkedIn: [Mohamed Gamal Nasser](https://www.linkedin.com/in/mohamed-gamal546/)

---

*Built as a hands-on learning and engineering portfolio project.*
