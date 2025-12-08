"""
Stream Validator Service
Validates M3U8 streams to ensure they're working before showing to users
"""

import httpx
import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

logger = logging.getLogger(__name__)

# Cache configuration
CACHE_DIR = Path("/mnt/encrypted_data/stream_validation_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
VALIDATION_CACHE_FILE = CACHE_DIR / "stream_validation.json"
CACHE_DURATION_HOURS = 12  # Re-validate every 12 hours


class StreamValidator:
    """Service for validating stream URLs"""
    
    def __init__(self):
        self.cache = self._load_cache()
    
    def _load_cache(self) -> Dict:
        """Load validation cache from disk"""
        try:
            if VALIDATION_CACHE_FILE.exists():
                with open(VALIDATION_CACHE_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load validation cache: {e}")
        return {}
    
    def _save_cache(self):
        """Save validation cache to disk"""
        try:
            with open(VALIDATION_CACHE_FILE, 'w') as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Failed to save validation cache: {e}")
    
    async def validate_stream(self, url: str, timeout: int = 5) -> bool:
        """
        Validate if a stream URL is working
        
        Args:
            url: M3U8 stream URL
            timeout: Timeout in seconds
            
        Returns:
            True if stream is working, False otherwise
        """
        # Check cache first
        cache_key = url
        if cache_key in self.cache:
            cached = self.cache[cache_key]
            cached_time = datetime.fromisoformat(cached['validated_at'])
            age = datetime.now(timezone.utc) - cached_time
            
            if age < timedelta(hours=CACHE_DURATION_HOURS):
                return cached['is_valid']
        
        # Validate stream
        is_valid = False
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                response = await client.head(url)
                
                # Check if response is successful
                if response.status_code == 200:
                    is_valid = True
                # Some servers don't support HEAD, try GET with range
                elif response.status_code == 405:
                    response = await client.get(
                        url,
                        headers={'Range': 'bytes=0-1024'}
                    )
                    is_valid = response.status_code in [200, 206]
                
        except Exception as e:
            logger.debug(f"Stream validation failed for {url[:50]}...: {e}")
            is_valid = False
        
        # Cache result
        self.cache[cache_key] = {
            'is_valid': is_valid,
            'validated_at': datetime.now(timezone.utc).isoformat()
        }
        self._save_cache()
        
        return is_valid
    
    async def validate_streams_batch(
        self, 
        urls: List[str], 
        max_concurrent: int = 10
    ) -> Dict[str, bool]:
        """
        Validate multiple streams concurrently
        
        Args:
            urls: List of stream URLs
            max_concurrent: Maximum concurrent validations
            
        Returns:
            Dict mapping URL to validity status
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def validate_with_semaphore(url):
            async with semaphore:
                is_valid = await self.validate_stream(url)
                return url, is_valid
        
        tasks = [validate_with_semaphore(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        validation_map = {}
        for result in results:
            if isinstance(result, tuple):
                url, is_valid = result
                validation_map[url] = is_valid
            else:
                # Exception occurred
                logger.error(f"Validation exception: {result}")
        
        return validation_map
    
    async def filter_working_channels(
        self, 
        channels: List[Dict[str, Any]],
        validate_all: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Filter out non-working channels
        
        Args:
            channels: List of channel dicts with 'stream_url' field
            validate_all: If False, use cached results when available
            
        Returns:
            List of working channels only
        """
        if not channels:
            return []
        
        # Extract URLs
        urls = [ch.get('stream_url') for ch in channels if ch.get('stream_url')]
        
        # If validate_all is False, check cache first
        if not validate_all:
            urls_to_validate = []
            for url in urls:
                if url not in self.cache:
                    urls_to_validate.append(url)
                else:
                    cached = self.cache[url]
                    cached_time = datetime.fromisoformat(cached['validated_at'])
                    age = datetime.now(timezone.utc) - cached_time
                    if age >= timedelta(hours=CACHE_DURATION_HOURS):
                        urls_to_validate.append(url)
            
            # Only validate uncached URLs
            if urls_to_validate:
                logger.info(f"Validating {len(urls_to_validate)} uncached streams...")
                await self.validate_streams_batch(urls_to_validate, max_concurrent=20)
        else:
            # Validate all
            logger.info(f"Validating {len(urls)} streams...")
            await self.validate_streams_batch(urls, max_concurrent=20)
        
        # Filter working channels
        working_channels = []
        for channel in channels:
            url = channel.get('stream_url')
            if url and url in self.cache and self.cache[url]['is_valid']:
                working_channels.append(channel)
        
        logger.info(f"Filtered channels: {len(working_channels)}/{len(channels)} working")
        return working_channels
    
    def get_validation_stats(self) -> Dict:
        """Get validation statistics"""
        if not self.cache:
            return {"total": 0, "valid": 0, "invalid": 0, "valid_percentage": 0}
        
        total = len(self.cache)
        valid = sum(1 for v in self.cache.values() if v['is_valid'])
        invalid = total - valid
        
        return {
            "total": total,
            "valid": valid,
            "invalid": invalid,
            "valid_percentage": round((valid / total * 100), 2) if total > 0 else 0
        }


# Global service instance
_stream_validator = None


def get_stream_validator() -> StreamValidator:
    """Get or create StreamValidator instance"""
    global _stream_validator
    
    if _stream_validator is None:
        _stream_validator = StreamValidator()
    
    return _stream_validator
