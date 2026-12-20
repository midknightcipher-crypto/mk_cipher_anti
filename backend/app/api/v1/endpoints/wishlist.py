"""Authenticated customer wishlist endpoints including remove and move-to-cart."""

from uuid import UUID

from fastapi import APIRouter

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.schemas.cart import (
    WishlistMoveToCartRequest,
    WishlistMoveToCartResponse,
    WishlistResponse,
    WishlistToggleRequest,
    WishlistToggleResponse,
)
from app.services.cart_service import WishlistService

router = APIRouter(prefix="/wishlist", tags=["wishlist"])


@router.get("", response_model=WishlistResponse, summary="Get signed-in customer's wishlist")
def get_wishlist(user: CurrentUser, db: DbSession) -> WishlistResponse:
    return WishlistService.get_wishlist(db, user.id)


@router.post(
    "/toggle",
    response_model=WishlistToggleResponse,
    summary="Toggle a product in the signed-in customer's wishlist",
)
def toggle_wishlist(
    payload: WishlistToggleRequest,
    user: CurrentUser,
    db: DbSession,
) -> WishlistToggleResponse:
    return WishlistService.toggle(db, user.id, payload)


@router.delete(
    "/items/{item_id}",
    response_model=WishlistResponse,
    summary="Remove a saved item from the customer's wishlist",
)
def remove_wishlist_item(
    item_id: UUID,
    user: CurrentUser,
    db: DbSession,
) -> WishlistResponse:
    return WishlistService.remove_item(db, user.id, item_id)


@router.post(
    "/items/{item_id}/move-to-cart",
    response_model=WishlistMoveToCartResponse,
    summary="Atomically move a wishlist item into the shopping bag",
)
def move_wishlist_item_to_cart(
    item_id: UUID,
    payload: WishlistMoveToCartRequest,
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
) -> WishlistMoveToCartResponse:
    return WishlistService.move_to_cart(
        db,
        settings=settings,
        user_id=user.id,
        item_id=item_id,
        payload=payload,
    )
