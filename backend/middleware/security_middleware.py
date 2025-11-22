"""
Security Middleware for API Protection
Implements rate limiting, request validation, and security headers
"""

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import logging
import re

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware to prevent abuse
    """
    
    def __init__(self, app, requests_per_minute: int = 60, requests_per_hour: int = 1000):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        
        # In-memory store (use Redis in production)
        self.request_counts_minute = defaultdict(list)
        self.request_counts_hour = defaultdict(list)
    
    async def dispatch(self, request: Request, call_next):
        # Get client IP
        client_ip = request.client.host
        now = datetime.now(timezone.utc)
        
        # Clean old entries (minute)
        minute_ago = now - timedelta(minutes=1)
        self.request_counts_minute[client_ip] = [
            ts for ts in self.request_counts_minute[client_ip] if ts > minute_ago
        ]
        
        # Clean old entries (hour)
        hour_ago = now - timedelta(hours=1)
        self.request_counts_hour[client_ip] = [
            ts for ts in self.request_counts_hour[client_ip] if ts > hour_ago
        ]
        
        # Check rate limits
        minute_count = len(self.request_counts_minute[client_ip])
        hour_count = len(self.request_counts_hour[client_ip])
        
        if minute_count >= self.requests_per_minute:
            logger.warning(f"Rate limit exceeded (minute): {client_ip}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Too many requests. Please try again later."},
                headers={"Retry-After": "60"}
            )
        
        if hour_count >= self.requests_per_hour:
            logger.warning(f"Rate limit exceeded (hour): {client_ip}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Hourly rate limit exceeded."},
                headers={"Retry-After": "3600"}
            )
        
        # Record request
        self.request_counts_minute[client_ip].append(now)
        self.request_counts_hour[client_ip].append(now)
        
        # Add rate limit headers
        response = await call_next(request)
        response.headers["X-RateLimit-Limit-Minute"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining-Minute"] = str(self.requests_per_minute - minute_count - 1)
        response.headers["X-RateLimit-Limit-Hour"] = str(self.requests_per_hour)
        response.headers["X-RateLimit-Remaining-Hour"] = str(self.requests_per_hour - hour_count - 1)
        
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Add security headers to all responses
    """
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        return response


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """
    Validate and sanitize incoming requests
    """
    
    # Patterns to detect common attacks
    SQL_INJECTION_PATTERNS = [
        r"(\bUNION\b.*\bSELECT\b)",
        r"(\bOR\b.*=.*)",
        r"(\bDROP\b.*\bTABLE\b)",
        r"(;\s*--)",
        r"(\bEXEC\b.*\()"
    ]
    
    XSS_PATTERNS = [
        r"<script[^>]*>.*?</script>",
        r"javascript:",
        r"onerror\s*=",
        r"onload\s*="
    ]
    
    async def dispatch(self, request: Request, call_next):
        # Check request path
        path = str(request.url.path)
        
        # Check for SQL injection in path
        for pattern in self.SQL_INJECTION_PATTERNS:
            if re.search(pattern, path, re.IGNORECASE):
                logger.warning(f"SQL injection attempt detected: {path} from {request.client.host}")
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Invalid request"}
                )
        
        # Check for XSS in path
        for pattern in self.XSS_PATTERNS:
            if re.search(pattern, path, re.IGNORECASE):
                logger.warning(f"XSS attempt detected: {path} from {request.client.host}")
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Invalid request"}
                )
        
        # Check content length
        if request.headers.get("content-length"):
            content_length = int(request.headers["content-length"])
            max_size = 100 * 1024 * 1024  # 100MB max (adjust as needed)
            
            if content_length > max_size:
                logger.warning(f"Request too large: {content_length} bytes from {request.client.host}")
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"detail": "Request body too large"}
                )
        
        response = await call_next(request)
        return response


class AuditLogMiddleware(BaseHTTPMiddleware):
    """
    Log all API requests for audit purposes
    """
    
    async def dispatch(self, request: Request, call_next):
        start_time = datetime.now(timezone.utc)
        
        # Log request
        logger.info(f"Request: {request.method} {request.url.path} from {request.client.host}")
        
        # Process request
        response = await call_next(request)
        
        # Log response
        duration = (datetime.now(timezone.utc) - start_time).total_seconds()
        logger.info(f"Response: {response.status_code} in {duration:.3f}s")
        
        return response
