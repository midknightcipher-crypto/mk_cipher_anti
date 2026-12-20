"""Create or clean up temporary Playwright audit accounts and records.

Usage:
  .venv\\Scripts\\python.exe scripts/pw_audit_fixture.py setup --tag <tag>
  .venv\\Scripts\\python.exe scripts/pw_audit_fixture.py cleanup --tag <tag>
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select, text

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.auth import Role, User, UserRole

PW_PASSWORD = "AuditPass123!"


def setup(tag: str) -> None:
    cust_email = f"{tag}.customer@example.com"
    admin_email = f"{tag}.admin@example.com"

    with SessionLocal() as db:
        customer_role = db.scalar(select(Role).where(Role.slug == "customer"))
        super_admin_role = db.scalar(select(Role).where(Role.slug == "super_admin"))
        if not customer_role or not super_admin_role:
            raise RuntimeError("Required roles (customer, super_admin) missing in DB")

        for email, first, role in (
            (cust_email, "AuditBuyer", customer_role),
            (admin_email, "AuditAdmin", super_admin_role),
        ):
            existing = db.scalar(select(User).where(User.email == email))
            if existing is None:
                user = User(
                    email=email,
                    password_hash=hash_password(PW_PASSWORD),
                    first_name=first,
                    last_name="PW",
                    is_active=True,
                    is_email_verified=True,
                )
                db.add(user)
                db.flush()
                db.add(UserRole(user_id=user.id, role_id=role.id))
        db.commit()

        # Check if CIPHER10 coupon exists
        coupon = db.execute(
            text("SELECT code, is_active FROM coupons WHERE code = 'CIPHER10'")
        ).fetchone()
        print(f"CIPHER10={coupon}")

    print(f"CUSTOMER_EMAIL={cust_email}")
    print(f"ADMIN_EMAIL={admin_email}")
    print(f"PASSWORD={PW_PASSWORD}")


def cleanup(tag: str) -> None:
    cust_email = f"{tag}.customer@example.com"
    admin_email = f"{tag}.admin@example.com"
    news_email = f"{tag}.news@example.com"
    contact_email = f"{tag}.contact@example.com"
    col_slug = f"pw-audit-{tag}"
    coupon_code = f"PW{tag[-6:].upper()}"

    with SessionLocal() as db:
        # Remove orders created by temp customer (cascade deletes items/history/addresses)
        db.execute(
            text(
                "DELETE FROM orders WHERE user_id IN (SELECT id FROM users WHERE email = :e) "
                "OR guest_email = :e"
            ),
            {"e": cust_email},
        )
        # Remove carts created by temp users
        db.execute(
            text(
                "DELETE FROM carts WHERE user_id IN "
                "(SELECT id FROM users WHERE email IN (:e1, :e2))"
            ),
            {"e1": cust_email, "e2": admin_email},
        )
        # Remove notifications/recently_viewed/wishlists/reviews for temp users
        for tbl in ("notifications", "recently_viewed_products", "wishlists", "reviews"):
            db.execute(
                text(
                    f"DELETE FROM {tbl} WHERE user_id IN "
                    "(SELECT id FROM users WHERE email IN (:e1, :e2))"
                ),
                {"e1": cust_email, "e2": admin_email},
            )
        # Remove admin activity logs created by temp admin
        db.execute(
            text(
                "DELETE FROM admin_activity_logs "
                "WHERE actor_user_id IN (SELECT id FROM users WHERE email = :e)"
            ),
            {"e": admin_email},
        )
        # Remove temporary content/catalog/promo rows
        db.execute(text("DELETE FROM banners WHERE title = :t"), {"t": f"PW Banner {tag}"})
        db.execute(text("DELETE FROM collections WHERE slug = :s"), {"s": col_slug})
        db.execute(text("DELETE FROM coupons WHERE code = :c"), {"c": coupon_code})
        db.execute(text("DELETE FROM contact_messages WHERE email = :e"), {"e": contact_email})
        db.execute(
            text("DELETE FROM newsletter_subscribers WHERE email = :e"),
            {"e": news_email},
        )
        # Remove temp users (cascades addresses, refresh_tokens, user_roles)
        db.execute(
            text("DELETE FROM users WHERE email IN (:e1, :e2)"),
            {"e1": cust_email, "e2": admin_email},
        )
        db.commit()

    print(f"CLEANED_UP_TAG={tag}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "cleanup"])
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if args.action == "setup":
        setup(args.tag)
    else:
        cleanup(args.tag)


if __name__ == "__main__":
    main()
