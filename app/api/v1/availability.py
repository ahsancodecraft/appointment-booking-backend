from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import CurrentUser, require_provider
from app.db.models import AvailabilityRuleModel
from app.db.session import get_db
from app.schemas.appointment import AvailabilityRuleCreateRequest, AvailabilityRuleResponse

router = APIRouter(prefix="/availability", tags=["availability"])


@router.post(
    "",
    response_model=AvailabilityRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_availability_rule(
    payload: AvailabilityRuleCreateRequest,
    current_user: CurrentUser = Depends(require_provider),
    db: Session = Depends(get_db),
) -> AvailabilityRuleResponse:
    row = AvailabilityRuleModel(
        provider_id=current_user.id,
        day_of_week=payload.day_of_week,
        start_hour=payload.start_hour,
        end_hour=payload.end_hour,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return AvailabilityRuleResponse.model_validate(row)
