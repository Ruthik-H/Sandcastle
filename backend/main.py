
import os
import hmac
import hashlib

from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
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


class EnvironmentUpdate(BaseModel):
    repository: str | None = None
    pull_request: int | None = None
    status: str | None = None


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
            {
                "id": env.id,
                "repository": env.repository,
                "pull_request": env.pull_request,
                "status": env.status
            }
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
        status=environment.status
    )

    db.add(new_environment)
    db.commit()
    db.refresh(new_environment)

    return {
        "message": "Environment created successfully",
        "environment": {
            "id": new_environment.id,
            "repository": new_environment.repository,
            "pull_request": new_environment.pull_request,
            "status": new_environment.status
        }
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
        return {"message": "Environment not found"}

    update_data = environment.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(existing_environment, key, value)

    db.commit()
    db.refresh(existing_environment)

    return {
        "message": "Environment updated successfully",
        "environment": {
            "id": existing_environment.id,
            "repository": existing_environment.repository,
            "pull_request": existing_environment.pull_request,
            "status": existing_environment.status
        }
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
        return {"message": "Environment not found"}

    db.delete(existing_environment)
    db.commit()

    return {
        "message": "Environment deleted successfully"
    }


# --------------------------------------------------
# GitHub Webhook: HMAC-SHA256 Signature Verification
# --------------------------------------------------

@app.post("/webhooks/github")
async def github_webhook(request: Request):

    # 1. Read the shared secret from environment variables
    secret = os.getenv("GITHUB_WEBHOOK_SECRET")

    if not secret:
        raise HTTPException(
            status_code=500,
            detail="Webhook secret is not configured"
        )

    # 2. Read the signature sent by GitHub
    signature = request.headers.get("X-Hub-Signature-256")

    if not signature:
        raise HTTPException(
            status_code=403,
            detail="Missing webhook signature"
        )

    # 3. Read the original request body
    body = await request.body()

    # 4. Calculate our expected HMAC-SHA256 signature
    expected_signature = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256
    ).hexdigest()

    # 5. Compare GitHub's signature with our signature
    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=403,
            detail="Invalid webhook signature"
        )

    # 6. Signature verified. Now process the JSON payload
    payload = await request.json()

    print("Verified GitHub webhook received!")
    print(payload)

    return {
        "message": "GitHub webhook verified successfully"
    }
