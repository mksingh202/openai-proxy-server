# proxy/crypto.py
import os
import binascii
from nacl.signing import SigningKey
from nacl.encoding import HexEncoder

class Ed25519Signer:
    def __init__(self, key_path: str):
        self.key_path = key_path
        if os.path.exists(self.key_path):
            with open(self.key_path, "rb") as f:
                raw = f.read().strip()
                try:
                    self.signing_key = SigningKey(raw, encoder=HexEncoder)
                except Exception:
                    # assume raw is seed bytes
                    self.signing_key = SigningKey(raw)
        else:
            # generate and save (hex)
            self.signing_key = SigningKey.generate()
            os.makedirs(os.path.dirname(self.key_path), exist_ok=True)
            with open(self.key_path, "wb") as f:
                f.write(self.signing_key.encode(encoder=HexEncoder))
        self.verify_key_hex = self.signing_key.verify_key.encode(encoder=HexEncoder).decode()

    def sign_hex(self, message: bytes) -> str:
        sig = self.signing_key.sign(message).signature
        return binascii.hexlify(sig).decode()

    @property
    def public_key_hex(self) -> str:
        return self.verify_key_hex
