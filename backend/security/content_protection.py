"""
Content Protection Module
Handles video watermarking, DRM, and access control
"""

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)


class ContentProtectionService:
    """
    Manages content protection, watermarking, and access tokens
    """
    
    def __init__(self, signing_key: bytes = None):
        """
        Initialize content protection service
        
        Args:
            signing_key: Secret key for HMAC signing
        """
        if signing_key is None:
            # In production, get from secure key management
            signing_key = secrets.token_bytes(32)
        
        self.signing_key = signing_key
    
    def generate_access_token(self, 
                            content_id: str, 
                            user_id: str, 
                            expiry_hours: int = 24) -> Dict:
        """
        Generate time-limited access token for content
        
        Args:
            content_id: Content identifier
            user_id: User identifier
            expiry_hours: Token validity in hours
        
        Returns:
            Dict with token and metadata
        """
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=expiry_hours)
        
        # Create token data
        token_id = str(uuid.uuid4())
        token_data = f"{token_id}:{content_id}:{user_id}:{int(expires_at.timestamp())}"
        
        # Sign token
        signature = hmac.new(
            self.signing_key,
            token_data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Combine token and signature
        access_token = f"{token_data}:{signature}"
        
        return {
            'access_token': access_token,
            'token_id': token_id,
            'content_id': content_id,
            'user_id': user_id,
            'issued_at': now.isoformat(),
            'expires_at': expires_at.isoformat(),
            'expiry_hours': expiry_hours
        }
    
    def verify_access_token(self, access_token: str) -> Optional[Dict]:
        """
        Verify and decode access token
        
        Args:
            access_token: Token to verify
        
        Returns:
            Dict with token data if valid, None otherwise
        """
        try:
            # Split token
            parts = access_token.split(':')
            if len(parts) != 5:
                logger.warning("Invalid token format")
                return None
            
            token_id, content_id, user_id, expires_ts, signature = parts
            
            # Reconstruct token data
            token_data = f"{token_id}:{content_id}:{user_id}:{expires_ts}"
            
            # Verify signature
            expected_signature = hmac.new(
                self.signing_key,
                token_data.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(signature, expected_signature):
                logger.warning(f"Invalid token signature for content {content_id}")
                return None
            
            # Check expiration
            expires_at = datetime.fromtimestamp(int(expires_ts), tz=timezone.utc)
            if datetime.now(timezone.utc) > expires_at:
                logger.info(f"Token expired for content {content_id}")
                return None
            
            return {
                'token_id': token_id,
                'content_id': content_id,
                'user_id': user_id,
                'expires_at': expires_at.isoformat(),
                'valid': True
            }
            
        except Exception as e:
            logger.error(f"Token verification failed: {e}")
            return None
    
    def generate_watermark_id(self, user_id: str, content_id: str) -> str:
        """
        Generate unique watermark identifier for content
        
        Args:
            user_id: User identifier
            content_id: Content identifier
        
        Returns:
            Watermark ID
        """
        # Create deterministic watermark ID based on user and content
        watermark_data = f"{user_id}:{content_id}:{datetime.now(timezone.utc).date()}"
        watermark_hash = hashlib.sha256(watermark_data.encode('utf-8')).hexdigest()[:16]
        
        return f"WM-{watermark_hash.upper()}"
    
    def generate_drm_keys(self, content_id: str) -> Dict:
        """
        Generate DRM encryption keys for content
        
        Args:
            content_id: Content identifier
        
        Returns:
            Dict with DRM keys
        """
        # Generate content encryption key (CEK)
        cek = secrets.token_bytes(16)  # AES-128
        cek_hex = cek.hex()
        
        # Generate key ID
        key_id = str(uuid.uuid4())
        
        # Generate initialization vector (IV)
        iv = secrets.token_bytes(16)
        iv_hex = iv.hex()
        
        return {
            'key_id': key_id,
            'content_id': content_id,
            'cek': cek_hex,
            'iv': iv_hex,
            'algorithm': 'AES-128-CBC',
            'generated_at': datetime.now(timezone.utc).isoformat()
        }
    
    def create_signed_url(self, 
                         base_url: str, 
                         content_id: str, 
                         user_id: str,
                         expiry_minutes: int = 60) -> str:
        """
        Create signed URL for secure content access
        
        Args:
            base_url: Base content URL
            content_id: Content identifier
            user_id: User identifier
            expiry_minutes: URL validity in minutes
        
        Returns:
            Signed URL
        """
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)
        expires_ts = int(expires_at.timestamp())
        
        # Create signature data
        signature_data = f"{base_url}:{content_id}:{user_id}:{expires_ts}"
        signature = hmac.new(
            self.signing_key,
            signature_data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Construct signed URL
        separator = '&' if '?' in base_url else '?'
        signed_url = f"{base_url}{separator}user={user_id}&expires={expires_ts}&signature={signature}"
        
        return signed_url
    
    def verify_signed_url(self, 
                         base_url: str, 
                         user_id: str, 
                         expires_ts: int, 
                         signature: str) -> bool:
        """
        Verify signed URL
        
        Args:
            base_url: Base content URL
            user_id: User identifier
            expires_ts: Expiration timestamp
            signature: URL signature
        
        Returns:
            True if valid, False otherwise
        """
        try:
            # Check expiration
            expires_at = datetime.fromtimestamp(expires_ts, tz=timezone.utc)
            if datetime.now(timezone.utc) > expires_at:
                logger.info("Signed URL expired")
                return False
            
            # Verify signature
            signature_data = f"{base_url}:{user_id}:{expires_ts}"
            expected_signature = hmac.new(
                self.signing_key,
                signature_data.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            return hmac.compare_digest(signature, expected_signature)
            
        except Exception as e:
            logger.error(f"Signed URL verification failed: {e}")
            return False


# Singleton instance
_content_protection_service = None

def get_content_protection_service() -> ContentProtectionService:
    """Get singleton content protection service instance"""
    global _content_protection_service
    if _content_protection_service is None:
        _content_protection_service = ContentProtectionService()
    return _content_protection_service


# Example usage
if __name__ == "__main__":
    cps = get_content_protection_service()
    
    # Generate access token
    token_data = cps.generate_access_token(
        content_id="video123",
        user_id="user456",
        expiry_hours=24
    )
    print("Access Token:", token_data)
    
    # Verify token
    verified = cps.verify_access_token(token_data['access_token'])
    print("Verified:", verified)
    
    # Generate watermark ID
    watermark = cps.generate_watermark_id("user456", "video123")
    print("Watermark ID:", watermark)
    
    # Generate DRM keys
    drm_keys = cps.generate_drm_keys("video123")
    print("DRM Keys:", drm_keys)
    
    # Create signed URL
    signed_url = cps.create_signed_url(
        "https://cdn.example.com/videos/video123.mp4",
        "video123",
        "user456",
        expiry_minutes=60
    )
    print("Signed URL:", signed_url)
