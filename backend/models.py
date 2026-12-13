
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    UniqueConstraint,
    func
)

from database import Base


# --------------------------------------------------
# Environment Model
# --------------------------------------------------

class Environment(Base):

    __tablename__ = "environments"

    __table_args__ = (
        UniqueConstraint(
            "repository",
            "pull_request",
            name="uq_environment_repository_pr"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    repository = Column(String(100), nullable=False)
    pull_request = Column(Integer, nullable=False)

    status = Column(String(50), nullable=False)

    source_branch = Column(String(255), nullable=True)
    target_branch = Column(String(255), nullable=True)
    commit_sha = Column(String(40), nullable=True)

    merged = Column(Boolean, nullable=False, default=False)


# --------------------------------------------------
# GitHub Webhook Delivery Model
# --------------------------------------------------

class WebhookDelivery(Base):

    __tablename__ = "webhook_deliveries"

    id = Column(Integer, primary_key=True, index=True)

    delivery_id = Column(String(255), nullable=False, unique=True)

    event = Column(String(100), nullable=False)
    action = Column(String(100), nullable=True)

    received_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
