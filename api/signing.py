import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

API_DIR = Path(__file__).parent
PRIVATE_KEY_FILE = API_DIR / "private_key.pem"
PUBLIC_KEY_FILE = API_DIR / "public_key.pem"


def _load_or_create_keys():
    env_private = os.getenv("VERDICT_PRIVATE_KEY")
    if env_private:
        private_key = serialization.load_pem_private_key(
            env_private.encode(), password=None
        )
        return private_key, private_key.public_key()

    if PRIVATE_KEY_FILE.exists() and PUBLIC_KEY_FILE.exists():
        private_key = serialization.load_pem_private_key(
            PRIVATE_KEY_FILE.read_bytes(), password=None
        )
        public_key = serialization.load_pem_public_key(PUBLIC_KEY_FILE.read_bytes())
        return private_key, public_key

    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    PRIVATE_KEY_FILE.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    PUBLIC_KEY_FILE.write_bytes(
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return private_key, public_key


PRIVATE_KEY, PUBLIC_KEY = _load_or_create_keys()


def get_public_key_pem():
    return PUBLIC_KEY.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()


def sign_verdict(payload, expires_minutes=5):
    now = datetime.now(timezone.utc)
    data = {
        **payload,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(data, PRIVATE_KEY, algorithm="EdDSA")


def verify_verdict(token):
    try:
        decoded = jwt.decode(token, PUBLIC_KEY, algorithms=["EdDSA"])
        return {"valid": True, "payload": decoded}
    except jwt.ExpiredSignatureError:
        return {"valid": False, "error": "expired"}
    except jwt.InvalidTokenError:
        return {"valid": False, "error": "invalid_or_tampered"}


if __name__ == "__main__":
    sample = {
        "session_id": "a1b2c3",
        "verdict": "verify",
        "risk": 0.13,
        "reasons": [],
    }
    token = sign_verdict(sample)
    print("Signed token:", token[:45] + "...")
    print("Check real token:", verify_verdict(token))
    print("Check fake token:", verify_verdict(token + "tamper"))