
import os
import hmac
import hashlib

from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel

import models
from database import SessionLocal


# --------------------------------------------------
# FastAPI Application
# --------------------------------------------------

app = FastAPI(
    title="Sandcastle API",
    description="Backend API for Sandcastle",
    version="1.0"
)


# --------------------------------------------------
# CORS Configuration
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Database Dependency
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------
# Request Models
# --------------------------------------------------

class EnvironmentCreate(BaseModel):
    repository: str
    pull_request: int
    status: str

    source_branch: str | None = None
    target_branch: str | None = None
    commit_sha: str | None = None
    merged: bool = False


class EnvironmentUpdate(BaseModel):
    repository: str | None = None
    pull_request: int | None = None
    status: str | None = None

    source_branch: str | None = None
    target_branch: str | None = None
    commit_sha: str | None = None
    merged: bool | None = None


# --------------------------------------------------
# Environment Response Helper
# --------------------------------------------------

def environment_data(env):

    return {
        "id": env.id,
        "repository": env.repository,
        "pull_request": env.pull_request,
        "status": env.status,
        "source_branch": env.source_branch,
        "target_branch": env.target_branch,
        "commit_sha": env.commit_sha,
        "merged": env.merged
    }


# --------------------------------------------------
# Root Endpoint
# --------------------------------------------------

@app.get("/")
def root():

    return {
        "message": "Welcome to Sandcastle and Running"
    }


# --------------------------------------------------
# GET: Fetch All Environments
# --------------------------------------------------

@app.get("/environments")
def get_environments(db: Session = Depends(get_db)):

    environments = db.query(models.Environment).all()

    return {
        "total": len(environments),
        "environments": [
            environment_data(env)
            for env in environments
        ]
    }


# --------------------------------------------------
# POST: Create an Environment
# --------------------------------------------------

@app.post("/environments")
def create_environment(
    environment: EnvironmentCreate,
    db: Session = Depends(get_db)
):

    new_environment = models.Environment(
        repository=environment.repository,
        pull_request=environment.pull_request,
        status=environment.status,
        source_branch=environment.source_branch,
        target_branch=environment.target_branch,
        commit_sha=environment.commit_sha,
        merged=environment.merged
    )

    try:
        db.add(new_environment)
        db.commit()
        db.refresh(new_environment)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="An environment already exists for this repository and PR"
        )

    return {
        "message": "Environment created successfully",
        "environment": environment_data(new_environment)
    }


# --------------------------------------------------
# PATCH: Update an Environment
# --------------------------------------------------

@app.patch("/environments/{environment_id}")
def update_environment(
    environment_id: int,
    environment: EnvironmentUpdate,
    db: Session = Depends(get_db)
):

    existing_environment = (
        db.query(models.Environment)
        .filter(models.Environment.id == environment_id)
        .first()
    )

    if not existing_environment:
        raise HTTPException(
            status_code=404,
            detail="Environment not found"
        )

    update_data = environment.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(existing_environment, key, value)

    try:
        db.commit()
        db.refresh(existing_environment)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Environment update conflicts with an existing record"
        )

    return {
        "message": "Environment updated successfully",
        "environment": environment_data(existing_environment)
    }


# --------------------------------------------------
# DELETE: Remove an Environment
# --------------------------------------------------

@app.delete("/environments/{environment_id}")
def delete_environment(
    environment_id: int,
    db: Session = Depends(get_db)
):

    existing_environment = (
        db.query(models.Environment)
        .filter(models.Environment.id == environment_id)
        .first()
    )

    if not existing_environment:
        raise HTTPException(
            status_code=404,
            detail="Environment not found"
        )

    db.delete(existing_environment)
    db.commit()

    return {
        "message": "Environment deleted successfully"
    }


# --------------------------------------------------
# GitHub Webhook
# HMAC Verification + Database Processing
# --------------------------------------------------

@app.post("/webhooks/github")
async def github_webhook(
    request: Request,
    db: Session = Depends(get_db)
):

    # 1. Read shared webhook secret

    secret = os.getenv("GITHUB_WEBHOOK_SECRET")

    if not secret:
        raise HTTPException(
            status_code=500,
            detail="Webhook secret is not configured"
        )

    # 2. Read GitHub signature

    signature = request.headers.get("X-Hub-Signature-256")

    if not signature:
        raise HTTPException(
            status_code=403,
            detail="Missing webhook signature"
        )

    # 3. Read original request body

    body = await request.body()

    # 4. Calculate expected HMAC signature

    expected_signature = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256
    ).hexdigest()

    # 5. Verify signature

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=403,
            detail="Invalid webhook signature"
        )

    # 6. Read JSON payload and GitHub headers

    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload"
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Webhook payload must be a JSON object"
        )

    event = request.headers.get("X-GitHub-Event")
    delivery_id = request.headers.get("X-GitHub-Delivery")
    action = payload.get("action")

    if not event or not delivery_id:
        raise HTTPException(
            status_code=400,
            detail="Missing GitHub event or delivery ID"
        )

    print("\n----------------------------------")
    print("Verified GitHub webhook received!")
    print("Delivery ID:", delivery_id)
    print("Event:", event)
    print("Action:", action)

    try:

        # 7. Register delivery inside the same transaction
        # as the PR update. This prevents duplicate processing.

        delivery = models.WebhookDelivery(
            delivery_id=delivery_id,
            event=event,
            action=action
        )

        db.add(delivery)
        db.flush()

        # 8. Process Pull Request events

        if event == "pull_request":

            repository = payload.get("repository") or {}
            pull_request = payload.get("pull_request") or {}

            head = pull_request.get("head") or {}
            base = pull_request.get("base") or {}

            repository_name = repository.get("full_name")
            pr_number = payload.get("number")

            if not repository_name or not isinstance(pr_number, int):
                raise HTTPException(
                    status_code=400,
                    detail="Missing repository name or PR number"
                )

            source_branch = head.get("ref")
            target_branch = base.get("ref")
            commit_sha = head.get("sha")
            merged = bool(pull_request.get("merged", False))

            print("\nPull Request Details:")
            print("Repository:", repository_name)
            print("PR Number:", pr_number)
            print("Source Branch:", source_branch)
            print("Target Branch:", target_branch)
            print("Commit SHA:", commit_sha)
            print("Merged:", merged)

            # 9. Find existing PR record

            environment = (
                db.query(models.Environment)
                .filter(
                    models.Environment.repository == repository_name,
                    models.Environment.pull_request == pr_number
                )
                .first()
            )

            # 10. Handle PR lifecycle actions

            if action == "opened":

                if environment is None:

                    environment = models.Environment(
                        repository=repository_name,
                        pull_request=pr_number,
                        status="pending"
                    )

                    db.add(environment)

                print("\nAction: Pull Request opened")

            elif action == "synchronize":

                if environment is None:

                    environment = models.Environment(
                        repository=repository_name,
                        pull_request=pr_number,
                        status="pending"
                    )

                    db.add(environment)

                print("\nAction: Pull Request synchronized")

            elif action == "reopened":

                if environment is None:

                    environment = models.Environment(
                        repository=repository_name,
                        pull_request=pr_number,
                        status="pending"
                    )

                    db.add(environment)

                else:

                    environment.status = "pending"

                print("\nAction: Pull Request reopened")

            elif action == "closed":

                if environment is None:

                    environment = models.Environment(
                        repository=repository_name,
                        pull_request=pr_number,
                        status="closed"
                    )

                    db.add(environment)

                else:

                    environment.status = "closed"

                print("\nAction: Pull Request closed")

            else:

                print("\nUnhandled Pull Request action:", action)

            # 11. Update PR information when action is supported

            if action in ("opened", "synchronize", "reopened", "closed"):

                environment.source_branch = source_branch
                environment.target_branch = target_branch
                environment.commit_sha = commit_sha
                environment.merged = merged

            print("Database record will be committed.")

        else:

            print("\nNon-Pull Request event:", event)

        # 12. Commit delivery and PR changes together

        db.commit()

    except IntegrityError:

        db.rollback()

        # Check whether this was an already-processed delivery

        existing_delivery = (
            db.query(models.WebhookDelivery)
            .filter(
                models.WebhookDelivery.delivery_id == delivery_id
            )
            .first()
        )

        if existing_delivery:

            print("Duplicate delivery ignored:", delivery_id)

            return {
                "message": "Duplicate webhook delivery ignored",
                "delivery_id": delivery_id
            }

        raise HTTPException(
            status_code=409,
            detail="Database uniqueness conflict"
        )

    except HTTPException:

        db.rollback()
        raise

    except Exception:

        db.rollback()
        raise

    print("Database transaction committed successfully.")
    print("----------------------------------\n")

    return {
        "message": "GitHub webhook processed successfully",
        "event": event,
        "action": action,
        "delivery_id": delivery_id
    }
