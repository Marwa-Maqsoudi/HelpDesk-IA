from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select, update

from app.controllers.subscription_controller import Actor, Database
from app.models.notification import Notification
from app.schemas.notification import NotificationPage, NotificationResponse, ReadAllResult, Scope
from app.services.notification_service import visible_notifications
from app.services.subscription_service import now_utc, problem


router = APIRouter(prefix="/notifications", tags=["Notifications"])
Tenant = Annotated[int | None, Query(gt=0)]
Cursor = Annotated[int | None, Query(gt=0)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("", response_model=NotificationPage)
def notifications(response: Response, db: Database, actor: Actor, organization_id: Tenant = None, scope: Scope | None = None,
                  unread: bool | None = None, cursor: Cursor = None, limit: Limit = 30):
    response.headers["Cache-Control"] = "private, no-store"
    visible = visible_notifications(actor.id, organization_id, scope)
    count = db.scalar(select(func.count()).select_from(Notification).where(*visible, Notification.read_at.is_(None)))
    query = select(Notification).where(*visible)
    if unread is not None:
        query = query.where(Notification.read_at.is_(None) if unread else Notification.read_at.is_not(None))
    if cursor is not None:
        query = query.where(Notification.id < cursor)
    rows = list(db.scalars(query.order_by(Notification.id.desc()).limit(limit + 1)))
    return {"items": rows[:limit], "next_cursor": rows[limit - 1].id if len(rows) > limit else None,
            "unread_count": count}


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_read(notification_id: int, db: Database, actor: Actor):
    filters = (*visible_notifications(actor.id), Notification.id == notification_id)
    row = db.scalar(update(Notification).where(*filters, Notification.read_at.is_(None))
                    .values(read_at=now_utc()).returning(Notification))
    if row is None:
        row = db.scalar(select(Notification).where(*filters))
    if row is None:
        raise problem("notification_not_found", "Notification introuvable.", 404)
    result = NotificationResponse.model_validate(row)
    db.commit()
    return result


@router.post("/read-all", response_model=ReadAllResult)
def mark_all_read(db: Database, actor: Actor, organization_id: Tenant = None, scope: Scope | None = None):
    result = db.execute(update(Notification).where(*visible_notifications(actor.id, organization_id, scope),
                                                   Notification.read_at.is_(None)).values(read_at=now_utc()).execution_options(synchronize_session=False))
    updated = result.rowcount
    db.commit()
    return {"updated": updated}
