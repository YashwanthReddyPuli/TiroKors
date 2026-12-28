"""Administrative server-side authentication recovery CLI.

Requires direct shell access to the TiroKors host/container.
Usage:
  python -m app.core.auth_cli reset-recovery
  python -m app.core.auth_cli reset-password
"""

from __future__ import annotations

import argparse
import getpass
from datetime import UTC, datetime

from sqlalchemy import delete

from app.core.database import get_session_factory
from app.core.owner import (
    _PH,
    _generate_recovery_codes,
    digest,
    validate_password,
)
from app.models import OwnerAuth, OwnerRecoveryCode, OwnerSession


def reset_recovery() -> None:
    now = datetime.now(UTC)
    codes = _generate_recovery_codes()
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1, with_for_update=True)
        if not auth_row:
            raise SystemExit("Owner account is not initialized yet. Use first-time setup in UI.")
        auth_row.failed_attempts = 0
        auth_row.cooldown_until = None
        db.execute(delete(OwnerRecoveryCode))
        for code in codes:
            db.add(OwnerRecoveryCode(code_digest=digest(code), created_at=now))
    print("Generated 8 new single-use recovery codes (store securely, shown once):")
    for code in codes:
        print(f"  {code}")


def reset_password() -> None:
    pw = getpass.getpass("New owner password (min 12 chars): ")
    confirm = getpass.getpass("Confirm new password: ")
    validate_password(pw, confirm)
    now = datetime.now(UTC)
    pw_hash = _PH.hash(pw)
    codes = _generate_recovery_codes()
    with get_session_factory().begin() as db:
        auth_row = db.get(OwnerAuth, 1, with_for_update=True)
        if auth_row is None:
            auth_row = OwnerAuth(
                id=1,
                password_hash=pw_hash,
                setup_completed=True,
                pending_ack_digest=None,
                failed_attempts=0,
                cooldown_until=None,
                password_updated_at=now,
                created_at=now,
            )
            db.add(auth_row)
        else:
            auth_row.password_hash = pw_hash
            auth_row.setup_completed = True
            auth_row.pending_ack_digest = None
            auth_row.failed_attempts = 0
            auth_row.cooldown_until = None
            auth_row.password_updated_at = now
        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        for code in codes:
            db.add(OwnerRecoveryCode(code_digest=digest(code), created_at=now))
    print("Owner password updated, all active sessions revoked, and fresh recovery codes issued:")
    for code in codes:
        print(f"  {code}")


def main() -> None:
    parser = argparse.ArgumentParser(description="TiroKors server-side auth administration")
    parser.add_argument(
        "command",
        choices=["reset-recovery", "reset-password"],
        help="Administrative recovery action",
    )
    args = parser.parse_args()
    if args.command == "reset-recovery":
        reset_recovery()
    elif args.command == "reset-password":
        reset_password()


if __name__ == "__main__":
    main()
