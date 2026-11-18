"""Gestão de contas: registo, autenticação com bloqueio temporário, OAuth state e associação ao LinkedIn."""

from __future__ import annotations

import re
import secrets
import shutil
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from sqlalchemy import delete, select

from growth_agent.accounts.models import OAuthState, UserAccount, upgrade_accounts
from growth_agent.accounts.passwords import hash_password, password_problems, verify_password
from growth_agent.constants import Workspace
from growth_agent.db import Database
from growth_agent.services.errors import DomainError, NotFound, ValidationFailed
from growth_agent.utils.dates import utcnow

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 5
STATE_TTL_MINUTES = 10
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

# Mensagem única para qualquer falha de autenticação: não revela se o email existe.
GENERIC_LOGIN_ERROR = "Email ou palavra-passe incorretos."


class AuthError(DomainError):
    pass


@dataclass
class LinkedInLoginResult:
    user: UserAccount
    created: bool
    linked: bool


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AccountService:
    def __init__(self, path: Path) -> None:
        self.db = Database(path, upgrade_fn=upgrade_accounts)

    # --- Registo e autenticação -----------------------------------------------------------------

    def register(self, email: str, password: str, display_name: str) -> UserAccount:
        email = normalize_email(email)
        name = display_name.strip()
        problems: list[str] = []
        if not _EMAIL_RE.match(email) or len(email) > 254:
            problems.append("Indica um email válido.")
        if not 2 <= len(name) <= 120:
            problems.append("O nome tem de ter entre 2 e 120 caracteres.")
        problems += password_problems(password)
        if problems:
            raise ValidationFailed(problems)
        with self.db.session() as s:
            if s.scalars(select(UserAccount).where(UserAccount.email == email)).first():
                raise ValidationFailed("Já existe uma conta com este email. Inicia sessão.")
            user = UserAccount(email=email, display_name=name, password_hash=hash_password(password))
            s.add(user)
            s.flush()
            return user

    def authenticate(self, email: str, password: str) -> UserAccount:
        email = normalize_email(email)
        now = utcnow()
        with self.db.session() as s:
            user = s.scalars(select(UserAccount).where(UserAccount.email == email)).first()
            if user is None:
                verify_password(password, None)  # tempo semelhante quando o email não existe
                raise AuthError(GENERIC_LOGIN_ERROR)
            if user.locked_until and user.locked_until > now:
                minutes = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
                raise AuthError(f"Demasiadas tentativas falhadas. Tenta novamente dentro de {minutes} minuto(s).")
            if not verify_password(password, user.password_hash):
                user.failed_attempts += 1
                if user.failed_attempts >= MAX_FAILED_ATTEMPTS:
                    user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                    user.failed_attempts = 0
                s.commit()
                raise AuthError(GENERIC_LOGIN_ERROR)
            user.failed_attempts = 0
            user.locked_until = None
            user.last_login_at = now
            return user

    def get(self, user_id: int) -> UserAccount:
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            return user

    def change_password(self, user_id: int, current: str, new: str) -> None:
        problems = password_problems(new)
        if problems:
            raise ValidationFailed(problems)
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            if user.password_hash and not verify_password(current, user.password_hash):
                raise AuthError("A palavra-passe atual está incorreta.")
            user.password_hash = hash_password(new)

    def set_email_and_password(self, user_id: int, email: str, password: str) -> None:
        """Permite a uma conta criada com o LinkedIn passar a entrar também com email e palavra-passe."""
        email = normalize_email(email)
        problems = ([] if _EMAIL_RE.match(email) else ["Indica um email válido."]) + password_problems(password)
        if problems:
            raise ValidationFailed(problems)
        with self.db.session() as s:
            other = s.scalars(select(UserAccount).where(UserAccount.email == email)).first()
            if other is not None and other.id != user_id:
                raise ValidationFailed("Esse email já está associado a outra conta.")
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            user.email = email
            user.password_hash = hash_password(password)

    # --- Preferências da conta ------------------------------------------------------------------

    def set_workspace(self, user_id: int, workspace: Workspace) -> None:
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            user.active_workspace = workspace.value

    def complete_onboarding(self, user_id: int, *, workspace: Workspace, profile_type: str | None) -> None:
        if profile_type not in (None, "person", "company"):
            raise ValidationFailed("Tipo de perfil inválido.")
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            user.active_workspace = workspace.value
            user.profile_type = profile_type
            user.onboarding_done = True

    def restart_onboarding(self, user_id: int) -> None:
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is not None:
                user.onboarding_done = False

    def delete_account(self, user_id: int, data_root: Path) -> None:
        """Elimina a conta e todos os dados do utilizador (ficheiros SQLite incluídos)."""
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            s.delete(user)
        folder = data_root / str(user_id)
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=False)

    # --- OAuth (LinkedIn) -------------------------------------------------------------------------

    def create_oauth_state(self, purpose: str, user_id: int | None = None) -> str:
        if purpose not in ("login", "connect"):
            raise ValueError("Finalidade OAuth desconhecida")
        state = secrets.token_urlsafe(32)
        with self.db.session() as s:
            s.execute(delete(OAuthState).where(OAuthState.created_at < utcnow() - timedelta(days=1)))
            s.add(OAuthState(state=state, purpose=purpose, user_id=user_id))
        return state

    def consume_oauth_state(self, state: str) -> OAuthState:
        """Valida e invalida o state (uso único). Lança AuthError se for desconhecido, usado ou expirado."""
        with self.db.session() as s:
            row = s.get(OAuthState, state) if state else None
            if row is None or row.used:
                raise AuthError("O pedido de autenticação é inválido ou já foi usado. Tenta novamente.")
            row.used = True
            if utcnow() - row.created_at > timedelta(minutes=STATE_TTL_MINUTES):
                s.commit()
                raise AuthError("O pedido de autenticação expirou. Tenta novamente.")
            return row

    def login_with_linkedin(self, *, sub: str, name: str, email: str | None, email_verified: bool,
                            link_user_id: int | None = None) -> LinkedInLoginResult:
        """Associa ou cria a conta a partir da identidade LinkedIn.

        Regras de segurança: nunca associa automaticamente a uma conta existente só pelo email (evita a
        apropriação de contas); a associação a uma conta existente só acontece quando o próprio utilizador
        a inicia, já com sessão aberta (``link_user_id``).
        """
        if not sub:
            raise AuthError("O LinkedIn não devolveu um identificador de membro.")
        with self.db.session() as s:
            existing = s.scalars(select(UserAccount).where(UserAccount.linkedin_sub == sub)).first()
            if link_user_id is not None:
                user = s.get(UserAccount, link_user_id)
                if user is None:
                    raise NotFound("A conta já não existe.")
                if existing is not None and existing.id != user.id:
                    raise AuthError("Esta conta LinkedIn já está associada a outra conta da aplicação.")
                user.linkedin_sub = sub
                user.last_login_at = utcnow()
                return LinkedInLoginResult(user, created=False, linked=True)
            if existing is not None:
                existing.last_login_at = utcnow()
                return LinkedInLoginResult(existing, created=False, linked=False)
            normalized = normalize_email(email) if email else None
            if normalized and s.scalars(select(UserAccount).where(UserAccount.email == normalized)).first():
                raise AuthError(
                    "Já existe uma conta com o email desta conta LinkedIn. Inicia sessão com email e palavra-passe "
                    "e associa o LinkedIn em Definições → Conta."
                )
            user = UserAccount(
                email=normalized if (normalized and email_verified) else None,
                display_name=(name or "Utilizador LinkedIn")[:120],
                linkedin_sub=sub,
                last_login_at=utcnow(),
            )
            s.add(user)
            s.flush()
            return LinkedInLoginResult(user, created=True, linked=False)

    def unlink_linkedin(self, user_id: int) -> None:
        with self.db.session() as s:
            user = s.get(UserAccount, user_id)
            if user is None:
                raise NotFound("A conta já não existe.")
            if not user.password_hash:
                raise ValidationFailed("Define primeiro um email e uma palavra-passe: o LinkedIn é a única forma de "
                                       "entrar nesta conta.")
            user.linkedin_sub = None

    def count(self) -> int:
        with self.db.session() as s:
            return len(list(s.scalars(select(UserAccount.id))))
