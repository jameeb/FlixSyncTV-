"""
Application-Level Encryption Module
Provides AES-256-GCM encryption for sensitive data
"""

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC as PBKDF2  # PBKDF2 was never a name in this library
from cryptography.hazmat.backends import default_backend
import os
import base64
import secrets


class EncryptionService:
    """
    Handles encryption/decryption of sensitive data using AES-256-GCM
    """
    
    def __init__(self, master_key: bytes = None):
        """
        Initialize encryption service with master key
        
        Args:
            master_key: 32-byte master encryption key (from environment)
        """
        if master_key is None:
            # Get from environment or generate (should be from secure key management)
            master_key_b64 = os.environ.get('ENCRYPTION_MASTER_KEY')
            if master_key_b64:
                self.master_key = base64.b64decode(master_key_b64)
            else:
                # Generate new key (ONLY for development - use proper key management in production)
                self.master_key = AESGCM.generate_key(bit_length=256)
                print("⚠️ WARNING: Generated new encryption key. Set ENCRYPTION_MASTER_KEY in production!")
        else:
            self.master_key = master_key
        
        self.aesgcm = AESGCM(self.master_key)
    
    def encrypt(self, plaintext: str, associated_data: str = None) -> dict:
        """
        Encrypt plaintext data
        
        Args:
            plaintext: Data to encrypt
            associated_data: Additional authenticated data (AAD)
        
        Returns:
            dict with 'ciphertext' and 'nonce' (both base64 encoded)
        """
        if not plaintext:
            raise ValueError("Cannot encrypt empty data")
        
        # Generate random nonce (12 bytes for GCM)
        nonce = secrets.token_bytes(12)
        
        # Prepare associated data
        aad = associated_data.encode('utf-8') if associated_data else b''
        
        # Encrypt
        ciphertext = self.aesgcm.encrypt(
            nonce,
            plaintext.encode('utf-8'),
            aad
        )
        
        return {
            'ciphertext': base64.b64encode(ciphertext).decode('utf-8'),
            'nonce': base64.b64encode(nonce).decode('utf-8'),
            'aad': associated_data
        }
    
    def decrypt(self, encrypted_data: dict) -> str:
        """
        Decrypt encrypted data
        
        Args:
            encrypted_data: dict with 'ciphertext', 'nonce', and optional 'aad'
        
        Returns:
            Decrypted plaintext string
        """
        ciphertext = base64.b64decode(encrypted_data['ciphertext'])
        nonce = base64.b64decode(encrypted_data['nonce'])
        aad = encrypted_data.get('aad', '')
        aad_bytes = aad.encode('utf-8') if aad else b''
        
        # Decrypt
        plaintext_bytes = self.aesgcm.decrypt(nonce, ciphertext, aad_bytes)
        
        return plaintext_bytes.decode('utf-8')
    
    def encrypt_dict(self, data: dict, fields_to_encrypt: list) -> dict:
        """
        Encrypt specific fields in a dictionary
        
        Args:
            data: Dictionary containing sensitive fields
            fields_to_encrypt: List of field names to encrypt
        
        Returns:
            Dictionary with encrypted fields
        """
        encrypted_data = data.copy()
        
        for field in fields_to_encrypt:
            if field in encrypted_data and encrypted_data[field]:
                # Encrypt the field
                encrypted = self.encrypt(str(encrypted_data[field]), associated_data=field)
                # Store as encrypted object
                encrypted_data[f'_encrypted_{field}'] = encrypted
                # Remove plaintext
                del encrypted_data[field]
        
        return encrypted_data
    
    def decrypt_dict(self, data: dict, fields_to_decrypt: list) -> dict:
        """
        Decrypt specific fields in a dictionary
        
        Args:
            data: Dictionary containing encrypted fields
            fields_to_decrypt: List of original field names
        
        Returns:
            Dictionary with decrypted fields
        """
        decrypted_data = data.copy()
        
        for field in fields_to_decrypt:
            encrypted_field_name = f'_encrypted_{field}'
            if encrypted_field_name in decrypted_data:
                # Decrypt the field
                decrypted = self.decrypt(decrypted_data[encrypted_field_name])
                # Restore original field
                decrypted_data[field] = decrypted
                # Remove encrypted version
                del decrypted_data[encrypted_field_name]
        
        return decrypted_data


class FieldLevelEncryption:
    """
    Provides field-level encryption for MongoDB documents
    """
    
    def __init__(self, encryption_service: EncryptionService):
        self.encryption_service = encryption_service
    
    def encrypt_user_pii(self, user_data: dict) -> dict:
        """
        Encrypt PII fields in user data
        
        Args:
            user_data: User document
        
        Returns:
            User document with encrypted PII
        """
        sensitive_fields = ['email', 'phone', 'address', 'payment_info']
        return self.encryption_service.encrypt_dict(user_data, sensitive_fields)
    
    def decrypt_user_pii(self, encrypted_user_data: dict) -> dict:
        """
        Decrypt PII fields in user data
        """
        sensitive_fields = ['email', 'phone', 'address', 'payment_info']
        return self.encryption_service.decrypt_dict(encrypted_user_data, sensitive_fields)
    
    def encrypt_content_metadata(self, content_data: dict) -> dict:
        """
        Encrypt sensitive content metadata
        """
        sensitive_fields = ['drm_keys', 'watermark_data', 'access_tokens']
        return self.encryption_service.encrypt_dict(content_data, sensitive_fields)
    
    def decrypt_content_metadata(self, encrypted_content_data: dict) -> dict:
        """
        Decrypt sensitive content metadata
        """
        sensitive_fields = ['drm_keys', 'watermark_data', 'access_tokens']
        return self.encryption_service.decrypt_dict(encrypted_content_data, sensitive_fields)


def derive_key_from_password(password: str, salt: bytes = None) -> tuple:
    """
    Derive encryption key from password using PBKDF2
    
    Args:
        password: User password
        salt: Salt for key derivation (generate if None)
    
    Returns:
        Tuple of (derived_key, salt)
    """
    if salt is None:
        salt = os.urandom(16)
    
    kdf = PBKDF2(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend()
    )
    
    key = kdf.derive(password.encode('utf-8'))
    
    return key, salt


# Singleton instance
_encryption_service = None

def get_encryption_service() -> EncryptionService:
    """Get singleton encryption service instance"""
    global _encryption_service
    if _encryption_service is None:
        _encryption_service = EncryptionService()
    return _encryption_service


# Example usage
if __name__ == "__main__":
    # Example: Encrypt user data
    enc_service = get_encryption_service()
    
    # Encrypt simple string
    encrypted = enc_service.encrypt("sensitive_data@example.com")
    print("Encrypted:", encrypted)
    
    decrypted = enc_service.decrypt(encrypted)
    print("Decrypted:", decrypted)
    
    # Encrypt dictionary fields
    user_data = {
        "user_id": "user123",
        "email": "user@example.com",
        "phone": "+1234567890",
        "role": "creator"
    }
    
    encrypted_user = enc_service.encrypt_dict(user_data, ['email', 'phone'])
    print("\nEncrypted user:", encrypted_user)
    
    decrypted_user = enc_service.decrypt_dict(encrypted_user, ['email', 'phone'])
    print("Decrypted user:", decrypted_user)
