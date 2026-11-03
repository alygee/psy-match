from collections.abc import Iterator

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import cli
from app.models.user import User, UserRole


@pytest.fixture
def run_cli(db_session: Session, monkeypatch: pytest.MonkeyPatch):
    class SessionContext:
        def __enter__(self) -> Session:
            return db_session

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(cli, "SessionLocal", SessionContext)

    def run(email: str, passwords: list[str]) -> None:
        answers: Iterator[str] = iter(passwords)
        monkeypatch.setattr(cli, "getpass", lambda _prompt: next(answers))
        monkeypatch.setattr("sys.argv", ["app.cli", "create-admin", "--email", email])
        cli.main()

    return run


def test_short_password_is_reprompted_without_traceback(
    run_cli, db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    run_cli("owner@example.com", ["short", "long-enough-password", "long-enough-password"])

    output = capsys.readouterr()
    assert "12" in output.err
    assert "Administrator created: owner@example.com" in output.out
    assert db_session.scalar(select(User.role).where(User.email == "owner@example.com")) == UserRole.ADMIN


def test_mismatched_passwords_are_reprompted(run_cli, capsys: pytest.CaptureFixture[str]) -> None:
    run_cli("owner@example.com", ["long-enough-password", "other-long-password", "long-enough-password", "long-enough-password"])

    output = capsys.readouterr()
    assert "do not match" in output.err
    assert "Administrator created" in output.out


def test_gives_up_after_three_bad_attempts(run_cli, db_session: Session) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run_cli("owner@example.com", ["short"] * 3)

    assert exit_info.value.code != 0
    assert db_session.scalar(select(User)) is None


def test_duplicate_email_exits_with_message(
    run_cli, admin_user: User, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run_cli(admin_user.email, ["long-enough-password", "long-enough-password"])

    assert exit_info.value.code == 1
    assert "already exists" in capsys.readouterr().err


def test_invalid_email_is_rejected_before_password_prompt(
    run_cli, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        run_cli("not-an-email", [])

    assert exit_info.value.code == 1
    assert "e-mail" in capsys.readouterr().err.lower()
