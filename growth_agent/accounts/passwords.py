"""Palavras-passe: hash com scrypt (biblioteca padrão), sal aleatório e comparação em tempo constante.

Formato guardado: ``scrypt$n$r$p$<sal base64>$<hash base64>`` — os parâmetros ficam guardados com o hash,
para poderem ser reforçados no futuro sem invalidar as contas existentes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
KEY_LENGTH = 32
MIN_LENGTH = 8
MAX_LENGTH = 128


def password_problems(password: str) -> list[str]:
    """Regras mínimas, explicadas ao utilizador. Devolve a lista de problemas (vazia se for válida)."""
    problems: list[str] = []
    if len(password) < MIN_LENGTH:
        problems.append(f"A palavra-passe tem de ter pelo menos {MIN_LENGTH} caracteres.")
    if len(password) > MAX_LENGTH:
        problems.append(f"A palavra-passe não pode ter mais de {MAX_LENGTH} caracteres.")
    if not re.search(r"[A-Za-zÀ-ÿ]", password) or not re.search(r"\d", password):
        problems.append("A palavra-passe tem de ter letras e números.")
    return problems


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                            dklen=KEY_LENGTH)
    return "$".join(["scrypt", str(SCRYPT_N), str(SCRYPT_R), str(SCRYPT_P),
                     base64.b64encode(salt).decode(), base64.b64encode(digest).decode()])


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(hash_b64)
        digest = hashlib.scrypt(password.encode("utf-8"), salt=base64.b64decode(salt_b64), n=int(n), r=int(r),
                                p=int(p), dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)
