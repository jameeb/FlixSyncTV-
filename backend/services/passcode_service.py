"""
Passcode Protection Service
Handles passcode encryption and verification for private content
"""

import hashlib
import secrets
from typing import Optional


class PasscodeService:
    """Service for managing content passcode protection"""
    
    @staticmethod
    def hash_passcode(passcode: str, salt: Optional[str] = None) -> tuple[str, str]:
        """
        Hash a passcode with salt for secure storage
        
        Args:
            passcode: Plain text passcode
            salt: Optional salt (generated if not provided)
            
        Returns:
            Tuple of (hashed_passcode, salt)
        """
        if not salt:
            salt = secrets.token_hex(16)
        
        # Use SHA-256 with salt
        passcode_with_salt = f"{passcode}{salt}"
        hashed = hashlib.sha256(passcode_with_salt.encode()).hexdigest()
        
        # Combine hash and salt for storage
        combined = f"{hashed}${salt}"
        return combined, salt
    
    @staticmethod
    def verify_passcode(input_passcode: str, stored_hash: str) -> bool:
        """
        Verify if input passcode matches stored hash
        
        Args:
            input_passcode: Passcode entered by user
            stored_hash: Stored hash from database (format: "hash$salt")
            
        Returns:
            True if passcode matches, False otherwise
        """
        try:
            # Extract hash and salt
            if '$' not in stored_hash:
                return False
            
            stored_hash_part, salt = stored_hash.split('$', 1)
            
            # Hash input with same salt
            input_with_salt = f"{input_passcode}{salt}"
            input_hash = hashlib.sha256(input_with_salt.encode()).hexdigest()
            
            # Constant-time comparison to prevent timing attacks
            return secrets.compare_digest(input_hash, stored_hash_part)
            
        except Exception:
            return False
    
    @staticmethod
    def generate_random_passcode(length: int = 6) -> str:
        """
        Generate a random numeric passcode
        
        Args:
            length: Number of digits (default 6)
            
        Returns:
            Random passcode as string
        """
        return ''.join([str(secrets.randbelow(10)) for _ in range(length)])
    
    @staticmethod
    def validate_passcode_strength(passcode: str) -> dict:
        """
        Validate passcode meets minimum requirements
        
        Args:
            passcode: Passcode to validate
            
        Returns:
            Dict with validation results
        """
        errors = []
        
        if len(passcode) < 4:
            errors.append("Passcode must be at least 4 characters")
        
        if len(passcode) > 50:
            errors.append("Passcode must be less than 50 characters")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors
        }


# Global service instance
_passcode_service = None


def get_passcode_service() -> PasscodeService:
    """Get or create PasscodeService instance"""
    global _passcode_service
    
    if _passcode_service is None:
        _passcode_service = PasscodeService()
    
    return _passcode_service
