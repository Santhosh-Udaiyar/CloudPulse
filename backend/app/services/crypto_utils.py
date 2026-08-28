import base64
from cryptography.fernet import Fernet
from app.config import Config

def _get_fernet() -> Fernet:
    """Instantiate Fernet with application configured key."""
    key = Config.FERNET_KEY
    if isinstance(key, str):
        key = key.encode('utf-8')
    return Fernet(key)

def encrypt_value(plain_text: str) -> str:
    """Encrypts a plaintext string and returns utf-8 encoded ciphertext."""
    if not plain_text:
        return ""
    fernet = _get_fernet()
    encrypted_bytes = fernet.encrypt(plain_text.encode('utf-8'))
    return encrypted_bytes.decode('utf-8')

def decrypt_value(cipher_text: str) -> str:
    """Decrypts ciphertext and returns the original plaintext."""
    if not cipher_text:
        return ""
    fernet = _get_fernet()
    decrypted_bytes = fernet.decrypt(cipher_text.encode('utf-8'))
    return decrypted_bytes.decode('utf-8')

def mask_access_key(access_key: str) -> str:
    """Masks AWS Access Key for safe UI display (e.g., AKIA****1234)."""
    if not access_key or len(access_key) < 8:
        return "AKIA****XXXX"
    return f"{access_key[:4]}****{access_key[-4:]}"
