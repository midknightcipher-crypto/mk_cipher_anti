"""Real signed Cloudinary image upload & destroy adapter via official REST API."""

import hashlib
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError

ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/avif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


@dataclass(frozen=True)
class CloudinaryUploadResult:
    public_id: str
    url: str
    secure_url: str
    resource_type: str
    file_format: str | None
    width: int | None
    height: int | None
    bytes_size: int | None
    folder: str


def sign_cloudinary_params(params: dict[str, Any], api_secret: str) -> str:
    """Compute Cloudinary SHA-1 request signature per official API spec."""
    filtered = {
        k: v
        for k, v in params.items()
        if v is not None and v != "" and k not in {"file", "api_key"}
    }
    serialized = "&".join(f"{k}={filtered[k]}" for k in sorted(filtered))
    return hashlib.sha1(f"{serialized}{api_secret}".encode()).hexdigest()


class CloudinaryClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._cloud_name = settings.cloudinary_cloud_name.strip()
        self._api_key = settings.cloudinary_api_key.strip()
        self._api_secret = settings.cloudinary_api_secret.strip()
        self._base_folder = settings.cloudinary_upload_folder.strip() or "midknight-cipher"
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self._cloud_name and self._api_key and self._api_secret)

    def _require_configured(self) -> None:
        if not self.is_configured:
            raise AppError(
                code="cloudinary_not_configured",
                message=(
                    "Cloudinary credentials are not configured on the backend. "
                    "Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and "
                    "CLOUDINARY_API_SECRET in backend/.env to enable live uploads."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    def upload_image(
        self,
        *,
        content: bytes,
        filename: str,
        content_type: str | None,
        subfolder: str = "products",
    ) -> CloudinaryUploadResult:
        self._require_configured()

        normalized_mime = (content_type or "").lower().strip()
        if normalized_mime not in ALLOWED_IMAGE_MIME_TYPES:
            raise AppError(
                code="invalid_image_type",
                message="Unsupported image format. Upload JPEG, PNG, WebP, or AVIF.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not content:
            raise AppError(
                code="empty_file",
                message="Uploaded image file is empty.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if len(content) > MAX_IMAGE_BYTES:
            raise AppError(
                code="file_too_large",
                message="Image file exceeds the 10 MB maximum size.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        folder = f"{self._base_folder}/{subfolder.strip('/')}"
        timestamp = str(int(time.time()))
        params_to_sign = {"folder": folder, "timestamp": timestamp}
        signature = sign_cloudinary_params(params_to_sign, self._api_secret)

        endpoint = f"https://api.cloudinary.com/v1_1/{self._cloud_name}/image/upload"
        data = {
            "api_key": self._api_key,
            "timestamp": timestamp,
            "folder": folder,
            "signature": signature,
        }
        files = {"file": (filename or "product-image.jpg", content, normalized_mime)}

        try:
            with httpx.Client(timeout=30.0, transport=self._transport) as client:
                response = client.post(endpoint, data=data, files=files)
        except httpx.HTTPError as exc:
            raise AppError(
                code="cloudinary_upload_failed",
                message=f"Could not reach Cloudinary upload service: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            detail = "Cloudinary rejected the image upload."
            try:
                err_body = response.json()
                detail = err_body.get("error", {}).get("message", detail)
            except Exception:
                pass
            raise AppError(
                code="cloudinary_upload_failed",
                message=detail,
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        payload = response.json()
        return CloudinaryUploadResult(
            public_id=str(payload["public_id"]),
            url=str(payload.get("url") or payload["secure_url"]),
            secure_url=str(payload["secure_url"]),
            resource_type=str(payload.get("resource_type") or "image"),
            file_format=payload.get("format"),
            width=int(payload["width"]) if payload.get("width") is not None else None,
            height=int(payload["height"]) if payload.get("height") is not None else None,
            bytes_size=int(payload["bytes"]) if payload.get("bytes") is not None else None,
            folder=folder,
        )

    def destroy_image(self, public_id: str) -> bool:
        """Delete an asset from Cloudinary if configured; skip local fixtures gracefully."""
        if public_id.startswith("mc-local/") or not self.is_configured:
            return False
        timestamp = str(int(time.time()))
        params_to_sign = {"public_id": public_id, "timestamp": timestamp}
        signature = sign_cloudinary_params(params_to_sign, self._api_secret)
        endpoint = f"https://api.cloudinary.com/v1_1/{self._cloud_name}/image/destroy"
        data = {
            "public_id": public_id,
            "api_key": self._api_key,
            "timestamp": timestamp,
            "signature": signature,
        }
        try:
            with httpx.Client(timeout=15.0, transport=self._transport) as client:
                response = client.post(endpoint, data=data)
            return response.status_code < 400
        except httpx.HTTPError:
            return False
