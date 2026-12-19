"""Sceau Ed25519 des blocs : clé d'autorité persistée localement."""
from __future__ import annotations

import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import config

_CACHE: dict[str, tuple[Ed25519PrivateKey, str]] = {}


def _charger_ou_creer(chemin: Path) -> tuple[Ed25519PrivateKey, str]:
    cle_cache = _CACHE.get(str(chemin))
    if cle_cache is not None:
        return cle_cache
    if chemin.exists():
        cle_privee = serialization.load_pem_private_key(chemin.read_bytes(), password=None)
        if not isinstance(cle_privee, Ed25519PrivateKey):
            raise RuntimeError("La clé d'autorité n'est pas une clé Ed25519.")
    else:
        cle_privee = Ed25519PrivateKey.generate()
        pem = cle_privee.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(pem)
        try:
            os.chmod(chemin, 0o600)
        except OSError:
            pass
    publique = cle_privee.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    resultat = (cle_privee, publique.hex())
    _CACHE[str(chemin)] = resultat
    return resultat


def _autorite() -> tuple[Ed25519PrivateKey, str]:
    return _charger_ou_creer(config.chemin_cle_privee())


def cle_publique_hex() -> str:
    return _autorite()[1]


def signer(message_hex: str) -> str:
    cle_privee, _ = _autorite()
    return cle_privee.sign(bytes.fromhex(message_hex)).hex()


def verifier_signature(message_hex: str, signature_hex: str, cle_publique: str | None = None) -> bool:
    """Vérifie une signature Ed25519 avec la clé d'autorité locale ou une clé fournie."""
    publique_hex = cle_publique or cle_publique_hex()
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        cle_publique_obj = Ed25519PublicKey.from_public_bytes(bytes.fromhex(publique_hex))
        cle_publique_obj.verify(bytes.fromhex(signature_hex), bytes.fromhex(message_hex))
        return True
    except Exception:
        return False
