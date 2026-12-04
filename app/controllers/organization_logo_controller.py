from io import BytesIO
import os
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.controllers.user_controller import get_current_user
from app.database import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.public_portal import PublicOrganization
from app.services.public_portal_service import public_organization
from app.services.subscription_service import SubscriptionService, problem


router = APIRouter(tags=["Organization logos"])
Database = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]


def logo_dir() -> Path:
    return Path(os.environ.get("PORTAL_LOGO_DIR", "data/public-logos")).resolve()


def reencode(data: bytes) -> bytes:
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
            width, height = image.size
            if not (1 <= width <= 2048 and 1 <= height <= 2048 and width * height <= 4_000_000):
                raise ValueError("Invalid dimensions")
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Animated logo")
            image.load()
            normalized = ImageOps.exif_transpose(image).convert("RGBA")
            # A new image prevents source metadata from being carried into the output.
            clean = Image.new("RGBA", normalized.size)
            clean.paste(normalized)
            output = BytesIO()
            clean.save(output, "PNG")
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise problem("invalid_logo", "Image PNG, JPEG ou WebP invalide.", 422) from error


@router.put("/organizations/{organization_id}/logo", response_model=PublicOrganization)
def upload_logo(organization_id: int, db: Database, actor: Actor, file: Annotated[UploadFile, File()]):
    service = SubscriptionService(db, organization_id)
    member = service.access(actor.id)
    if member is None or member.role != "owner":
        raise problem("forbidden", "Accès refusé.", 403)
    service.require_operational(member)
    org = db.get(Organization, organization_id)
    limit = int(os.environ.get("PORTAL_LOGO_MAX_BYTES", "2097152"))
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise problem("logo_too_large", "Logo trop volumineux.", 413)
    encoded = reencode(data)
    key = uuid4().hex
    root = logo_dir()
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{key}.png"
    with target.open("xb") as output:
        output.write(encoded)
    try:
        org.managed_logo_key = key
        org.logo_url = f"/public/logos/{key}"
        db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return public_organization(org)


@router.get("/public/logos/{key}", response_class=FileResponse)
def public_logo(key: str, db: Database):
    if len(key) != 32 or any(c not in "0123456789abcdef" for c in key):
        raise problem("logo_not_found", "Logo introuvable.", 404)
    active = db.scalar(select(Organization.id).where(
        Organization.managed_logo_key == key, Organization.is_active.is_(True),
    ))
    path = logo_dir() / f"{key}.png"
    if active is None or not path.is_file() or path.is_symlink():
        raise problem("logo_not_found", "Logo introuvable.", 404)
    return FileResponse(path, media_type="image/png", headers={"X-Content-Type-Options": "nosniff"})
