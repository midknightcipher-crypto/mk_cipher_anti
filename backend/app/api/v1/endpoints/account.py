"""Customer account dashboard, reviews, return requests, and notifications endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile, status

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.integrations.cloudinary_client import CloudinaryClient
from app.schemas.account import (
    AccountSummaryResponse,
    CreateReturnRequestInput,
    CustomerReviewListResponse,
    EligibleReturnOrderResponse,
    NotificationItem,
    NotificationListResponse,
    NotificationReadAllResponse,
    NotificationReadUpdateRequest,
    ReturnPolicyResponse,
    ReturnRequestListResponse,
    ReturnRequestResponse,
)
from app.services.account_service import AccountService

router = APIRouter(prefix="/account", tags=["account-engagement"])


@router.get(
    "/summary",
    response_model=AccountSummaryResponse,
    summary="Fetch customer dashboard counts",
)
def get_account_summary(user: CurrentUser, db: DbSession) -> AccountSummaryResponse:
    return AccountService.get_summary(db, user.id)


@router.get(
    "/reviews",
    response_model=CustomerReviewListResponse,
    summary="List the signed-in customer's product reviews",
)
def list_my_reviews(
    user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 12,
) -> CustomerReviewListResponse:
    return AccountService.list_my_reviews(db, user.id, page=page, page_size=page_size)


@router.delete(
    "/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a customer's own review",
)
def delete_my_review(review_id: UUID, user: CurrentUser, db: DbSession) -> None:
    AccountService.delete_my_review(db, user.id, review_id)


@router.get(
    "/returns/policy",
    response_model=ReturnPolicyResponse,
    summary="Fetch configurable return and exchange policy",
)
def get_return_policy(db: DbSession) -> ReturnPolicyResponse:
    return AccountService.get_return_policy(db)


@router.get(
    "/returns/eligible-orders",
    response_model=list[EligibleReturnOrderResponse],
    summary="List customer's orders eligible for return or exchange under policy",
)
def list_eligible_return_orders(
    user: CurrentUser, db: DbSession
) -> list[EligibleReturnOrderResponse]:
    return AccountService.list_eligible_return_orders(db, user.id)


@router.post(
    "/returns/upload-image",
    summary="Upload supporting return/exchange photo via Cloudinary",
)
async def upload_return_image(
    _user: CurrentUser,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
) -> dict[str, str]:
    content = await file.read()
    res = CloudinaryClient(settings).upload_image(
        content=content,
        filename=file.filename or "return-evidence.jpg",
        content_type=file.content_type,
        subfolder="returns",
    )
    return {"secure_url": res.secure_url, "public_id": res.public_id}


@router.get(
    "/returns",
    response_model=ReturnRequestListResponse,
    summary="List the signed-in customer's return requests",
)
def list_my_returns(
    user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> ReturnRequestListResponse:
    return AccountService.list_my_returns(db, user.id, page=page, page_size=page_size)


@router.post(
    "/returns",
    response_model=ReturnRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a return request for an owned delivered order",
)
def create_return_request(
    payload: CreateReturnRequestInput,
    user: CurrentUser,
    db: DbSession,
) -> ReturnRequestResponse:
    return AccountService.create_return_request(db, user.id, payload)


@router.get(
    "/notifications",
    response_model=NotificationListResponse,
    summary="List customer notifications with unread count",
)
def list_my_notifications(
    user: CurrentUser,
    db: DbSession,
    unread_only: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> NotificationListResponse:
    return AccountService.list_notifications(
        db, user.id, unread_only=unread_only, page=page, page_size=page_size
    )


@router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationItem,
    summary="Mark a notification read or unread",
)
def update_notification_read(
    notification_id: UUID,
    payload: NotificationReadUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> NotificationItem:
    return AccountService.set_notification_read(
        db, user.id, notification_id, is_read=payload.is_read
    )


@router.post(
    "/notifications/read-all",
    response_model=NotificationReadAllResponse,
    summary="Mark all customer notifications as read",
)
def mark_all_notifications_read(user: CurrentUser, db: DbSession) -> NotificationReadAllResponse:
    return AccountService.mark_all_notifications_read(db, user.id)


@router.get(
    "/support-messages",
    summary="Track customer's own submitted support inquiries",
)
def list_my_support_messages(user: CurrentUser, db: DbSession) -> list[dict[str, object]]:
    return AccountService.list_my_support_messages(db, user.id)
