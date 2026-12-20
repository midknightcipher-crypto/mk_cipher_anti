from fastapi import APIRouter

from app.api.v1.endpoints import (
    account,
    admin_catalog,
    admin_console,
    admin_homepage,
    auth,
    cart,
    health,
    orders,
    payments,
    shipping,
    storefront,
    users,
    wishlist,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(account.router)
api_router.include_router(storefront.router)
api_router.include_router(cart.router)
api_router.include_router(wishlist.router)
api_router.include_router(orders.router)
api_router.include_router(payments.router)
api_router.include_router(shipping.router)
api_router.include_router(admin_homepage.router)
api_router.include_router(admin_catalog.router)
api_router.include_router(admin_console.router)
