from uuid import UUID

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.user import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfileResponse, summary="Get current user profile")
def read_me(user: CurrentUser, db: DbSession) -> UserProfileResponse:
    return UserService().get_profile(db, user)


@router.patch("/me", response_model=UserProfileResponse, summary="Update current user profile")
def update_me(
    payload: UpdateProfileRequest,
    user: CurrentUser,
    db: DbSession,
) -> UserProfileResponse:
    return UserService().update_profile(db, user, payload)


@router.get(
    "/addresses",
    response_model=list[AddressResponse],
    summary="List saved addresses for current user",
)
def list_addresses(user: CurrentUser, db: DbSession) -> list[AddressResponse]:
    rows = UserService().list_addresses(db, user)
    return [AddressResponse.model_validate(row) for row in rows]


@router.post(
    "/addresses",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new address",
)
def create_address(
    payload: AddressCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> AddressResponse:
    row = UserService().create_address(db, user, payload)
    return AddressResponse.model_validate(row)


@router.patch(
    "/addresses/{address_id}",
    response_model=AddressResponse,
    summary="Update a saved address",
)
def update_address(
    address_id: UUID,
    payload: AddressUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> AddressResponse:
    row = UserService().update_address(db, user, address_id, payload)
    return AddressResponse.model_validate(row)


@router.delete(
    "/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved address",
)
def delete_address(
    address_id: UUID,
    user: CurrentUser,
    db: DbSession,
) -> Response:
    UserService().delete_address(db, user, address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
