"""Category endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.db import get_db
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.services.audit_service import record_audit
from app.services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=List[CategoryOut], tags=["categories"])
async def list_categories(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    service = CategoryService(session)
    categories = await service.list_categories()
    return [CategoryOut.model_validate(c) for c in categories]


@router.post(
    "", response_model=CategoryOut, status_code=status.HTTP_201_CREATED, tags=["categories"]
)
async def create_category(
    payload: CategoryCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = CategoryService(session)
    if await service.get_by_slug(payload.slug):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists")
    category = await service.create_category(
        payload.name, payload.slug, payload.description, current_user.id
    )
    await record_audit(
        session,
        action="category.create",
        user_id=current_user.id,
        target=str(category.id),
        meta={"slug": category.slug},
        ip_address=request.client.host if request.client is not None else None,
    )
    return CategoryOut.model_validate(category)


@router.patch("/{category_id}", response_model=CategoryOut, tags=["categories"])
async def update_category(
    category_id: int,
    payload: CategoryUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = CategoryService(session)
    fields = payload.model_dump(exclude_unset=True)
    if "slug" in fields:
        existing = await service.get_by_slug(fields["slug"])
        if existing is not None and existing.id != category_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug already exists")
    category = await service.update_category(category_id, **fields)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    await record_audit(
        session,
        action="category.update",
        user_id=current_user.id,
        target=str(category_id),
        meta={"fields": sorted(fields.keys())},
        ip_address=request.client.host if request.client is not None else None,
    )
    return CategoryOut.model_validate(category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["categories"])
async def delete_category(
    category_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = CategoryService(session)
    ok = await service.delete_category(category_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    await record_audit(
        session,
        action="category.delete",
        user_id=current_user.id,
        target=str(category_id),
        ip_address=request.client.host if request.client is not None else None,
    )
    return
