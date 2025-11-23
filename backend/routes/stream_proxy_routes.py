"""
Stream Proxy Routes
Proxies HLS streams to add proper headers and bypass CORS
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse, Response
import httpx
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/stream-proxy", tags=["Stream Proxy"])

@router.get("/pluto/{path:path}")
async def proxy_pluto_stream(path: str):
    """
    Proxy Pluto TV streams with proper headers
    """
    try:
        # Reconstruct the full Pluto TV URL
        url = f"https://cfd-v4-service-channel-stitcher-use1-1.prd.pluto.tv/{path}"
        
        logger.info(f"Proxying Pluto TV stream: {url}")
        
        # Make request with proper headers
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': '*/*',
                'Accept-Language': 'en-US,en;q=0.9',
                'Origin': 'https://pluto.tv',
                'Referer': 'https://pluto.tv/'
            }
            
            response = await client.get(url, headers=headers, follow_redirects=True)
            
            if response.status_code != 200:
                logger.error(f"Pluto TV stream error: {response.status_code}")
                raise HTTPException(status_code=response.status_code, detail="Stream not available")
            
            # Return the stream with proper CORS headers
            return Response(
                content=response.content,
                media_type=response.headers.get('content-type', 'application/vnd.apple.mpegurl'),
                headers={
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Methods': 'GET, OPTIONS',
                    'Access-Control-Allow-Headers': '*',
                    'Cache-Control': 'no-cache'
                }
            )
            
    except httpx.HTTPError as e:
        logger.error(f"HTTP error proxying stream: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to proxy stream: {str(e)}")
    except Exception as e:
        logger.error(f"Error proxying stream: {e}")
        raise HTTPException(status_code=500, detail=f"Stream proxy error: {str(e)}")
