"""Central ORM model registry importing all 52 MIDKNIGHT CIPHER tables."""

from app.db.base import Base
from app.models.auth import (
    Address,
    EmailVerificationToken,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
    UserSession,
)
from app.models.catalog import (
    Category,
    Collection,
    Color,
    Department,
    Inventory,
    Product,
    ProductCollection,
    ProductImage,
    ProductTag,
    ProductVariant,
    Size,
    Tag,
)
from app.models.content_ops import (
    AdminActivityLog,
    Banner,
    ContactMessage,
    HomepageSection,
    NewsletterSubscriber,
    Notification,
    SiteSetting,
)
from app.models.coupons import Coupon, CouponUsage
from app.models.inventory import InventoryMovement
from app.models.media import MediaAsset
from app.models.orders import (
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    PaymentEvent,
    ReturnRequest,
    Shipment,
    ShipmentItem,
    ShipmentTrackingEvent,
    ShipmentWebhookEvent,
)
from app.models.returns_reviews import Refund, ReturnItem, Review, ReviewImage
from app.models.shopping import (
    Cart,
    CartItem,
    RecentlyViewedProduct,
    RecentSearch,
    Wishlist,
    WishlistItem,
)

__all__ = [
    "Base",
    # Auth & RBAC (9)
    "User",
    "Role",
    "Permission",
    "RolePermission",
    "UserRole",
    "UserSession",
    "EmailVerificationToken",
    "PasswordResetToken",
    "Address",
    # Media (1)
    "MediaAsset",
    # Catalog & Inventory snapshot (12)
    "Department",
    "Category",
    "Collection",
    "Size",
    "Color",
    "Product",
    "ProductImage",
    "ProductVariant",
    "ProductCollection",
    "Tag",
    "ProductTag",
    "Inventory",
    # Inventory Movements (1)
    "InventoryMovement",
    # Shopping (6)
    "Cart",
    "CartItem",
    "Wishlist",
    "WishlistItem",
    "RecentlyViewedProduct",
    "RecentSearch",
    # Coupons (2)
    "Coupon",
    "CouponUsage",
    # Orders, Payments, Shipments, Returns (9)
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Payment",
    "PaymentEvent",
    "Shipment",
    "ShipmentItem",
    "ShipmentTrackingEvent",
    "ShipmentWebhookEvent",
    "ReturnRequest",
    # Return Items, Refunds, Reviews (4)
    "ReturnItem",
    "Refund",
    "Review",
    "ReviewImage",
    # Content & Operations (7)
    "Banner",
    "HomepageSection",
    "Notification",
    "ContactMessage",
    "SiteSetting",
    "AdminActivityLog",
    "NewsletterSubscriber",
]
