import enum
from sqlalchemy import String, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB
from app.db.base import Base

class BusinessPlan(str, enum.Enum):
    free = "free"
    pro = "pro"
    enterprise = "enterprise"

class Business(Base):
    __tablename__ = "businesses"

    name: Mapped[str] = mapped_column(String, nullable=False)
    plan: Mapped[BusinessPlan] = mapped_column(Enum(BusinessPlan, name="business_plan_enum", create_type=True), nullable=False)
    api_key: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    settings: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    stripe_customer_id: Mapped[str] = mapped_column(String, nullable=True, index=True)

    users = relationship("User", back_populates="business")
    subscriptions = relationship("Subscription", back_populates="business")
