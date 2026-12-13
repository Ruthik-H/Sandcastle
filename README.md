# 🏰 Sandcastle
### Ephemeral Pull Request Preview Environments

**Every Pull Request. Its Own Isolated Preview.**

Sandcastle is a cloud-native DevOps platform designed to create isolated, temporary preview environments for GitHub Pull Requests.

The goal is to automate the journey from a GitHub PR event to an independently deployable application preview, using Docker-based infrastructure and cloud-native technologies.

> **Project status:** Webhook ingestion and database integration implemented. Automated preview provisioning, unique preview URLs, and cleanup are under development.

---

## 🏗️ System Architecture

![Sandcastle System Architecture](docs/architecture/sandcastle-architecture.webp)

The architecture illustrates the current implementation and the planned infrastructure roadmap. Solid connections represent implemented components; dashed connections represent planned capabilities.

---

## 🎯 Project Objectives

- Automate the handling of GitHub Pull Request events.
- Maintain Pull Request environment metadata in PostgreSQL.
- Build isolated Docker-based preview environments.
- Assign unique preview URLs to individual Pull Requests.
- Automatically clean up preview resources when Pull Requests close.
- Explore cloud infrastructure automation using AWS and Terraform.

---

## ⚙️ Current Implementation

### 1. GitHub Webhook Integration

Sandcastle receives GitHub Pull Request events through a FastAPI webhook endpoint.

Supported event actions:

- `opened` — Register a new Pull Request environment.
- `synchronize` — Update Pull Request commit metadata.
- `reopened` — Reset the environment status to pending.
- `closed` — Mark the environment as closed and record its merge status.

The webhook integration includes:

- HMAC-SHA256 signature verification.
- GitHub delivery ID tracking.
- Duplicate delivery protection.
- Pull Request metadata extraction.
- Database transaction handling.

### 2. Backend API

Built using Python and FastAPI.

Implemented endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API health/root response |
| GET | `/environments` | Retrieve environments |
| POST | `/environments` | Create an environment |
| PATCH | `/environments/{id}` | Update an environment |
| DELETE | `/environments/{id}` | Delete an environment |
| POST | `/webhooks/github` | Receive GitHub webhooks |

### 3. Database Integration

PostgreSQL stores Pull Request environment records and webhook delivery history.

**Environments**

Stores repository name, PR number, status, source branch, target branch, commit SHA, and merge state.

**Webhook Deliveries**

Stores GitHub delivery IDs, event types, actions, and received timestamps.

A unique constraint on repository and Pull Request number prevents duplicate environment records.

### 4. Dockerized Frontend

The frontend uses a multi-stage Docker build:

1. Node.js builds the React application using Vite.
2. Nginx Alpine serves the generated static production files.
3. The frontend runs as a Docker container.

### 5. Dockerized Backend

The FastAPI backend runs inside a Python Docker container and connects to PostgreSQL through the `sandcastle-network` Docker bridge network.

---

## 🧰 Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy |
| Containers | Docker, Docker Compose (planned) |
| Web Server | Nginx |
| Version Control | Git, GitHub |
| Webhook Exposure | Cloudflare Tunnel |
| Cloud Infrastructure | AWS (planned) |
| Infrastructure as Code | Terraform (planned) |
| Orchestration | Kubernetes (planned) |
| CI/CD | GitHub Actions / Jenkins (planned) |

---

## 🔄 Planned Preview Environment Lifecycle

The central feature under development is automated Pull Request preview provisioning.

Intended workflow:

1. A developer opens or updates a GitHub Pull Request.
2. GitHub sends a webhook event to Sandcastle.
3. The backend identifies the repository, PR number, branch, and commit SHA.
4. The Preview Engine fetches the exact Pull Request commit.
5. A Docker image is built from the application source.
6. An isolated container is launched for that Pull Request.
7. A reverse proxy routes traffic to its unique preview URL.
8. When the Pull Request closes, the corresponding preview resources are cleaned up.

Each Pull Request will have its own isolated environment so changes in one PR do not affect another PR's preview.

**Note:** Automated image building, container provisioning, unique URL routing, and resource cleanup are planned capabilities, not yet implemented.

---

## 🚀 Getting Started

### Prerequisites

- Git
- Docker Desktop
- WSL2 with Ubuntu (for the current development setup)
- Python 3.12
- Node.js 22 and npm
- A GitHub repository for webhook testing

### 1. Clone the repository

```bash
git clone https://github.com/Ruthik-H/Sandcastle.git
cd Sandcastle
```

### 2. Configure the backend environment

Create `backend/.env` with the following variables:

```env
DATABASE_URL=postgresql://sandcastle:YOUR_DB_PASSWORD@sandcastle-postgres:5432/sandcastle
GITHUB_WEBHOOK_SECRET=YOUR_GITHUB_WEBHOOK_SECRET
```

Use your own database password and webhook secret. Never commit this file.

### 3. Create the Docker network

```bash
docker network create sandcastle-network
```

If it already exists, continue without recreating it.

### 4. Start PostgreSQL

```bash
docker run -d \
  --name sandcastle-postgres \
  --network sandcastle-network \
  -e POSTGRES_USER=sandcastle \
  -e POSTGRES_PASSWORD=YOUR_DB_PASSWORD \
  -e POSTGRES_DB=sandcastle \
  -v sandcastle-postgres-data:/var/lib/postgresql/data \
  --restart unless-stopped \
  postgres:16
```

Use the same database password in `backend/.env`.

**Note:** The current development database requires the existing schema and migrations. The command above creates a fresh database and does not automatically apply the project's schema migrations.

### 5. Build and start the backend

```bash
docker build -t sandcastle-backend:local ./backend
```

```bash
docker run -d \
  --name sandcastle-backend \
  --network sandcastle-network \
  -p 8000:8000 \
  --env-file backend/.env \
  --restart unless-stopped \
  sandcastle-backend:local
```

### 6. Start the frontend development server

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open:

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API documentation: http://localhost:8000/docs

### 7. Production frontend Docker build

From the repository root:

```bash
docker build \
  -f frontend/Dockerfile.preview \
  -t sandcastle-preview:local \
  ./frontend
```

Run:

```bash
docker run -d \
  --name sandcastle-preview-test \
  -p 8081:80 \
  sandcastle-preview:local
```

Open http://localhost:8081.

The current frontend API configuration targets the local backend. Remote preview-domain API routing is a future improvement.

### 8. GitHub Webhook Setup

For local webhook development, expose the FastAPI backend using Cloudflare Quick Tunnel:

```bash
cloudflared tunnel --url http://localhost:8000
```

Configure the GitHub repository webhook:

- Payload URL: Your Cloudflare HTTPS URL followed by `/webhooks/github`
- Content type: `application/json`
- Secret: Same value as `GITHUB_WEBHOOK_SECRET`
- Events: Pull Requests

Keep the tunnel running while testing. Quick Tunnel URLs can change when restarted.

---

## 🗺️ Roadmap

### Phase 1 — Webhook and Database Integration

- [x] FastAPI backend
- [x] GitHub webhook endpoint
- [x] HMAC-SHA256 signature verification
- [x] Pull Request event processing
- [x] PostgreSQL integration
- [x] Duplicate delivery protection
- [x] Environment REST API
- [x] Production frontend Docker image
- [x] Nginx-based frontend serving

### Phase 2 — Preview Environment Engine

- [ ] Git repository and commit manager
- [ ] Fetch exact Pull Request commit SHA
- [ ] Automated Docker image builds
- [ ] Isolated container provisioning
- [ ] PR-specific preview URLs
- [ ] Reverse proxy routing
- [ ] Automated cleanup on PR closure

### Phase 3 — Cloud Infrastructure

- [ ] AWS VPC and subnet architecture
- [ ] AWS application hosting
- [ ] Application Load Balancer
- [ ] Route 53 DNS integration
- [ ] Terraform infrastructure provisioning
- [ ] IAM and infrastructure security

### Phase 4 — Advanced DevOps

- [ ] Kubernetes orchestration
- [ ] CI/CD pipeline automation
- [ ] Monitoring and logging
- [ ] Resource limits and isolation
- [ ] Automated deployment lifecycle

---

## 🔐 Security Considerations

- Verify GitHub webhook signatures before processing payloads.
- Use delivery IDs to prevent duplicate webhook processing.
- Keep secrets in environment variables.
- Exclude `.env` files from version control.
- Isolate future preview workloads using container-level controls.
- Apply resource limits and access restrictions to preview environments.

---

## 📌 Project Vision

Sandcastle aims to demonstrate how GitHub automation, backend engineering, containerization, database management, and cloud infrastructure can work together to build an automated preview deployment platform.

The long-term goal is to develop a self-managed alternative to hosted Pull Request preview workflows, with Docker-based isolation and cloud-native infrastructure.

---

## 👨‍💻 Author

**Ruthik H.**

Computer Science and Information Technology

Interested in Cloud Engineering, DevOps, AWS, Docker, Infrastructure as Code, and Kubernetes.

**GitHub:** [Ruthik-H](https://github.com/Ruthik-H)

---

*Sandcastle — Building isolated environments, one Pull Request at a time.*