"""
Secure Key Management Module
Handles encryption keys, API keys, and secrets
"""

import os
import json
import base64
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)


def _cipher():
    """AES-256-GCM with ENCRYPTION_MASTER_KEY. Without that key, keys are not written at all
    in production; outside production they are written in clear and logged as such."""
    if os.environ.get('ENCRYPTION_MASTER_KEY'):
        from security.encryption import EncryptionService
        return EncryptionService()
    from security.session_auth import is_production
    if is_production():
        raise RuntimeError("ENCRYPTION_MASTER_KEY is required to store keys in production")
    logger.warning("ENCRYPTION_MASTER_KEY not set: key files are NOT encrypted (development only)")
    return None


def _seal(key_data: dict) -> dict:
    c = _cipher()
    if c is None:
        return {**key_data, 'sealed': False}
    return {**key_data, 'key_value': c.encrypt(key_data['key_value'], key_data['key_name']), 'sealed': True}


def _open(key_data: dict) -> dict:
    if key_data.get('sealed'):
        from security.encryption import EncryptionService
        key_data = {**key_data, 'key_value': EncryptionService().decrypt(key_data['key_value'])}
    return key_data


class KeyManagementService:
    """
    Manages encryption keys and secrets
    Supports key rotation and secure storage
    """
    
    def __init__(self, keys_dir: str = "/mnt/encrypted_data/keys"):
        """
        Initialize key management service
        
        Args:
            keys_dir: Directory for storing encrypted keys
        """
        self.keys_dir = Path(keys_dir)
        self.keys_dir.mkdir(parents=True, exist_ok=True)
        
        # Key rotation policy (days)
        self.rotation_policy = {
            'master_key': 90,  # Rotate every 90 days
            'api_keys': 30,     # Rotate every 30 days
            'session_keys': 1   # Rotate daily
        }
    
    def generate_master_key(self) -> bytes:
        """
        Generate new 256-bit master encryption key
        
        Returns:
            32-byte encryption key
        """
        return secrets.token_bytes(32)
    
    def generate_api_key(self, prefix: str = "sk") -> str:
        """
        Generate secure API key
        
        Args:
            prefix: Key prefix for identification
        
        Returns:
            API key string
        """
        # Generate 32 bytes of randomness
        random_bytes = secrets.token_bytes(32)
        # Encode as base64
        key = base64.b64encode(random_bytes).decode('utf-8')
        # Add prefix
        return f"{prefix}_{key}"
    
    def store_key(self, key_name: str, key_value: str, key_type: str = "api") -> bool:
        """
        Store key securely (encrypted at rest)
        
        Args:
            key_name: Unique key identifier
            key_value: Key value to store
            key_type: Type of key (api, master, session)
        
        Returns:
            Success boolean
        """
        try:
            key_data = {
                'key_name': key_name,
                'key_value': key_value,
                'key_type': key_type,
                'created_at': datetime.now(timezone.utc).isoformat(),
                'expires_at': (datetime.now(timezone.utc) + timedelta(days=self.rotation_policy.get(f'{key_type}_keys', 30))).isoformat(),
                'rotation_count': 0
            }
            
            key_data = _seal(key_data)
            key_file = self.keys_dir / f"{key_name}.json"
            with open(key_file, 'w') as f:
                json.dump(key_data, f, indent=2)
            
            # Restrict permissions
            os.chmod(key_file, 0o600)
            
            logger.info(f"Stored key: {key_name} (type: {key_type})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store key {key_name}: {e}")
            return False
    
    def retrieve_key(self, key_name: str) -> Optional[str]:
        """
        Retrieve key by name
        
        Args:
            key_name: Key identifier
        
        Returns:
            Key value or None if not found/expired
        """
        try:
            key_file = self.keys_dir / f"{key_name}.json"
            
            if not key_file.exists():
                logger.warning(f"Key not found: {key_name}")
                return None
            
            with open(key_file, 'r') as f:
                key_data = _open(json.load(f))
            
            # Check expiration
            expires_at = datetime.fromisoformat(key_data['expires_at'])
            if datetime.now(timezone.utc) > expires_at:
                logger.warning(f"Key expired: {key_name}")
                return None
            
            return key_data['key_value']
            
        except Exception as e:
            logger.error(f"Failed to retrieve key {key_name}: {e}")
            return None
    
    def rotate_key(self, key_name: str, key_type: str = "api") -> Optional[str]:
        """
        Rotate a key (generate new, mark old as deprecated)
        
        Args:
            key_name: Key to rotate
            key_type: Type of key
        
        Returns:
            New key value or None on failure
        """
        try:
            # Retrieve old key
            old_key_file = self.keys_dir / f"{key_name}.json"
            
            if old_key_file.exists():
                with open(old_key_file, 'r') as f:
                    old_key_data = json.load(f)
                
                # Archive old key
                archive_name = f"{key_name}_v{old_key_data['rotation_count']}"
                archive_file = self.keys_dir / "archive" / f"{archive_name}.json"
                archive_file.parent.mkdir(exist_ok=True)
                
                old_key_data['deprecated_at'] = datetime.now(timezone.utc).isoformat()
                with open(archive_file, 'w') as f:
                    json.dump(old_key_data if old_key_data.get('sealed') else _seal(old_key_data), f, indent=2)
                os.chmod(archive_file, 0o600)
                
                rotation_count = old_key_data['rotation_count'] + 1
            else:
                rotation_count = 0
            
            # Generate new key
            if key_type == 'master':
                new_key = base64.b64encode(self.generate_master_key()).decode('utf-8')
            else:
                new_key = self.generate_api_key()
            
            # Store new key
            new_key_data = {
                'key_name': key_name,
                'key_value': new_key,
                'key_type': key_type,
                'created_at': datetime.now(timezone.utc).isoformat(),
                'expires_at': (datetime.now(timezone.utc) + timedelta(days=self.rotation_policy.get(f'{key_type}_keys', 30))).isoformat(),
                'rotation_count': rotation_count
            }
            
            with open(old_key_file, 'w') as f:
                json.dump(_seal(new_key_data), f, indent=2)
            os.chmod(old_key_file, 0o600)
            
            logger.info(f"Rotated key: {key_name} (rotation #{rotation_count})")
            return new_key
            
        except Exception as e:
            logger.error(f"Failed to rotate key {key_name}: {e}")
            return None
    
    def check_key_expiration(self, key_name: str) -> Dict:
        """
        Check if key needs rotation
        
        Args:
            key_name: Key to check
        
        Returns:
            Dict with expiration status
        """
        try:
            key_file = self.keys_dir / f"{key_name}.json"
            
            if not key_file.exists():
                return {'exists': False}
            
            with open(key_file, 'r') as f:
                key_data = json.load(f)
            
            expires_at = datetime.fromisoformat(key_data['expires_at'])
            now = datetime.now(timezone.utc)
            days_until_expiration = (expires_at - now).days
            
            return {
                'exists': True,
                'expired': now > expires_at,
                'days_until_expiration': days_until_expiration,
                'needs_rotation': days_until_expiration < 7,  # Warning 7 days before
                'expires_at': key_data['expires_at'],
                'created_at': key_data['created_at']
            }
            
        except Exception as e:
            logger.error(f"Failed to check key expiration: {e}")
            return {'exists': False, 'error': str(e)}
    
    def list_keys(self) -> list:
        """
        List all stored keys
        
        Returns:
            List of key metadata
        """
        keys = []
        
        try:
            for key_file in self.keys_dir.glob("*.json"):
                with open(key_file, 'r') as f:
                    key_data = json.load(f)
                
                keys.append({
                    'key_name': key_data['key_name'],
                    'key_type': key_data['key_type'],
                    'created_at': key_data['created_at'],
                    'expires_at': key_data['expires_at'],
                    'rotation_count': key_data['rotation_count']
                })
        
        except Exception as e:
            logger.error(f"Failed to list keys: {e}")
        
        return keys


class EnvironmentKeyProvider:
    """
    Provides keys from environment variables (recommended for production)
    """
    
    @staticmethod
    def get_master_key() -> Optional[bytes]:
        """Get master encryption key from environment"""
        key_b64 = os.environ.get('ENCRYPTION_MASTER_KEY')
        if key_b64:
            return base64.b64decode(key_b64)
        return None
    
    @staticmethod
    def get_api_key(service_name: str) -> Optional[str]:
        """
        Get API key for external service
        
        Args:
            service_name: Service identifier (e.g., 'openai', 'stripe')
        
        Returns:
            API key or None
        """
        env_var = f"{service_name.upper()}_API_KEY"
        return os.environ.get(env_var)
    
    @staticmethod
    def get_database_url() -> str:
        """Get database connection URL"""
        return os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
    
    @staticmethod
    def get_jwt_secret() -> str:
        """Get JWT signing secret: the same single source the sign-in code uses."""
        from security.session_auth import jwt_secret
        return jwt_secret()


# Singleton instance
_key_management_service = None

def get_key_management_service() -> KeyManagementService:
    """Get singleton key management service instance"""
    global _key_management_service
    if _key_management_service is None:
        _key_management_service = KeyManagementService()
    return _key_management_service


# Example usage
if __name__ == "__main__":
    kms = get_key_management_service()
    
    # Generate and store API key
    api_key = kms.generate_api_key(prefix="flixsync")
    print("Generated API key:", api_key)
    
    kms.store_key("flixsync_api_key", api_key, "api")
    
    # Retrieve key
    retrieved = kms.retrieve_key("flixsync_api_key")
    print("Retrieved key:", retrieved)
    
    # Check expiration
    status = kms.check_key_expiration("flixsync_api_key")
    print("Key status:", status)
    
    # List all keys
    keys = kms.list_keys()
    print("All keys:", keys)
