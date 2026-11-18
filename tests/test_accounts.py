"""Contas: palavras-passe, registo, autenticação, bloqueio, OAuth state e associação ao LinkedIn."""

from __future__ import annotations

from datetime import timedelta

import pytest

from growth_agent.accounts.models import OAuthState, UserAccount
from growth_agent.accounts.passwords import hash_password, password_problems, verify_password
from growth_agent.accounts.service import GENERIC_LOGIN_ERROR, MAX_FAILED_ATTEMPTS, AccountService, AuthError
from growth_agent.constants import Workspace
from growth_agent.services.errors import ValidationFailed
from growth_agent.utils.dates import utcnow


@pytest.fixture
def accounts(tmp_path):  # noqa: ANN001, ANN201
    service = AccountService(tmp_path / "accounts.db")
    yield service
    service.db.dispose()


def test_password_hash_is_salted_and_verifiable():
    first, second = hash_password("segredo123"), hash_password("segredo123")
    assert first != second  # sal diferente
    assert first.startswith("scrypt$")
    assert verify_password("segredo123", first)
    assert not verify_password("Segredo123", first)
    assert not verify_password("x", None)
    assert not verify_password("x", "formato$invalido")


@pytest.mark.parametrize(("password", "ok"), [("curta1", False), ("semnumeros", False), ("12345678", False),
                                              ("boa-senha-1", True)])
def test_password_rules(password, ok):
    assert (password_problems(password) == []) is ok


def test_register_and_login(accounts):
    user = accounts.register(" Ana@Exemplo.PT ", "palavra123", "Ana Silva")
    assert user.email == "ana@exemplo.pt"
    assert user.password_hash != "palavra123"
    logged = accounts.authenticate("ANA@exemplo.pt", "palavra123")
    assert logged.id == user.id
    assert logged.last_login_at is not None


def test_register_validation_and_duplicates(accounts):
    with pytest.raises(ValidationFailed) as exc:
        accounts.register("nao-e-email", "curta", "A")
    assert len(exc.value.messages) >= 3
    accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    with pytest.raises(ValidationFailed, match="Já existe"):
        accounts.register("ANA@exemplo.pt", "palavra123", "Ana")


def test_login_errors_do_not_reveal_if_email_exists(accounts):
    accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    with pytest.raises(AuthError) as wrong_password:
        accounts.authenticate("ana@exemplo.pt", "errada123")
    with pytest.raises(AuthError) as unknown_email:
        accounts.authenticate("ninguem@exemplo.pt", "errada123")
    assert wrong_password.value.user_message == unknown_email.value.user_message == GENERIC_LOGIN_ERROR


def test_account_is_locked_after_repeated_failures(accounts):
    accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    for _ in range(MAX_FAILED_ATTEMPTS):
        with pytest.raises(AuthError):
            accounts.authenticate("ana@exemplo.pt", "errada123")
    with pytest.raises(AuthError, match="Demasiadas tentativas"):
        accounts.authenticate("ana@exemplo.pt", "palavra123")  # mesmo com a palavra-passe certa
    with accounts.db.session() as s:  # simula o fim do bloqueio
        s.query(UserAccount).one().locked_until = utcnow() - timedelta(seconds=1)
    assert accounts.authenticate("ana@exemplo.pt", "palavra123")


def test_change_password(accounts):
    user = accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    with pytest.raises(AuthError):
        accounts.change_password(user.id, "errada123", "nova-senha-1")
    accounts.change_password(user.id, "palavra123", "nova-senha-1")
    assert accounts.authenticate("ana@exemplo.pt", "nova-senha-1")


def test_onboarding_and_workspace(accounts):
    user = accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    assert not user.onboarding_done
    accounts.complete_onboarding(user.id, workspace=Workspace.REAL, profile_type="person")
    user = accounts.get(user.id)
    assert user.onboarding_done and user.profile_type == "person" and user.active_workspace == "workspace"
    with pytest.raises(ValidationFailed):
        accounts.complete_onboarding(user.id, workspace=Workspace.REAL, profile_type="outro")


def test_delete_account_removes_user_and_data(accounts, tmp_path):
    user = accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    folder = tmp_path / "users" / str(user.id)
    folder.mkdir(parents=True)
    (folder / "workspace.db").write_text("x")
    accounts.delete_account(user.id, tmp_path / "users")
    assert not folder.exists()
    assert accounts.count() == 0


def test_oauth_state_is_single_use_and_expires(accounts):
    state = accounts.create_oauth_state("login")
    assert accounts.consume_oauth_state(state).purpose == "login"
    with pytest.raises(AuthError, match="já foi usado"):
        accounts.consume_oauth_state(state)
    with pytest.raises(AuthError):
        accounts.consume_oauth_state("inventado")
    old = accounts.create_oauth_state("login")
    with accounts.db.session() as s:
        s.get(OAuthState, old).created_at = utcnow() - timedelta(minutes=11)
    with pytest.raises(AuthError, match="expirou"):
        accounts.consume_oauth_state(old)


def test_linkedin_login_creates_and_reuses_account(accounts):
    first = accounts.login_with_linkedin(sub="abc", name="Rui", email="rui@exemplo.pt", email_verified=True)
    assert first.created and first.user.email == "rui@exemplo.pt" and first.user.password_hash is None
    again = accounts.login_with_linkedin(sub="abc", name="Rui", email="rui@exemplo.pt", email_verified=True)
    assert not again.created and again.user.id == first.user.id


def test_linkedin_never_takes_over_existing_email_account(accounts):
    accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    with pytest.raises(AuthError, match="Já existe uma conta"):
        accounts.login_with_linkedin(sub="xyz", name="Ana", email="ana@exemplo.pt", email_verified=True)


def test_linkedin_link_to_logged_in_account_and_unlink(accounts):
    user = accounts.register("ana@exemplo.pt", "palavra123", "Ana")
    result = accounts.login_with_linkedin(sub="xyz", name="Ana", email="ana@exemplo.pt", email_verified=True,
                                          link_user_id=user.id)
    assert result.linked and accounts.get(user.id).linkedin_sub == "xyz"
    other = accounts.register("rui@exemplo.pt", "palavra123", "Rui")
    with pytest.raises(AuthError, match="outra conta"):
        accounts.login_with_linkedin(sub="xyz", name="Rui", email=None, email_verified=False, link_user_id=other.id)
    accounts.unlink_linkedin(user.id)
    assert accounts.get(user.id).linkedin_sub is None


def test_linkedin_only_account_cannot_unlink_without_password(accounts):
    result = accounts.login_with_linkedin(sub="abc", name="Rui", email=None, email_verified=False)
    with pytest.raises(ValidationFailed):
        accounts.unlink_linkedin(result.user.id)
    accounts.set_email_and_password(result.user.id, "rui@exemplo.pt", "palavra123")
    accounts.unlink_linkedin(result.user.id)
    assert accounts.authenticate("rui@exemplo.pt", "palavra123")
