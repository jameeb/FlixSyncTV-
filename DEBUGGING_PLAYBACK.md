# Debugging SportsStream Playback Issue

## Steps to Debug

### 1. Open Browser Console
- Press F12 or right-click → Inspect
- Go to "Console" tab
- Keep it open while testing

### 2. Navigate to SportsStream
1. Go to http://localhost:3000
2. Login
3. Click "FlixSyncTV"
4. Click "SportsStream" in header

### 3. Click "Watch Now" on Any Channel
Look for these console messages:

**Expected Logs:**
```
🎯 handlePlayStream called with stream: {...}
🎯 Stream URL: https://...m3u8
🎯 Is M3U8? true
🎬 Player effect triggered
🎬 showPlayer: true
🎬 currentStream: {...}
🎬 videoRef.current: <video>
🎬 Initializing player for: [Channel Name]
🎬 Stream URL: https://...m3u8
✅ HLS.js is supported, initializing...
✅ HLS manifest parsed, attempting autoplay...
```

### 4. Check What's Wrong

**If you see "No stream URL available":**
- Stream object doesn't have `stream_url` field
- Check the debug JSON displayed

**If video element appears but stays black:**
- HLS.js initialization failed
- Check for HLS error messages in console
- Look for CORS errors

**If you see console errors:**
- Copy the exact error message
- Share it so I can fix

### 5. Alternative Test

If nothing works, try this direct test:
1. Open: http://localhost:3000
2. Open Console
3. Paste this:
```javascript
// Test HLS.js directly
const video = document.createElement('video');
video.controls = true;
video.style.width = '100%';
video.style.height = '400px';
document.body.appendChild(video);

if (Hls.isSupported()) {
  const hls = new Hls();
  hls.loadSource('https://30a-tv.com/feeds/vidaa/golf.m3u8');
  hls.attachMedia(video);
  hls.on(Hls.Events.MANIFEST_PARSED, () => {
    console.log('✅ HLS working!');
    video.play();
  });
} else {
  console.log('❌ HLS not supported');
}
```

### 6. What to Share

Please share:
1. **Console logs** (everything starting with 🎬 or 🎯)
2. **Any error messages** (especially red ones)
3. **What you see** on screen:
   - Black video player?
   - "No stream URL available" message?
   - Nothing happens?
   - Player dialog doesn't open?

## Common Issues & Fixes

### Issue: "No stream URL available"
**Cause**: Stream object missing `stream_url` field
**Fix**: Check the debug JSON shown in the player

### Issue: Black video player
**Cause**: HLS.js failed to initialize or stream is blocked
**Fix**: Check console for HLS errors

### Issue: CORS error
**Cause**: Stream doesn't allow cross-origin requests
**Fix**: Some streams may not be accessible (most IPTV-org streams should work)

### Issue: "manifestIncompatibleCodecsError"
**Cause**: Browser doesn't support the stream's codec (H.264/AAC)
**Fix**: Try a different channel or browser (Chrome/Edge work best)

## Quick Test Channels

These should work:
1. **ACCDN** - `https://raycom-accdn-firetv.amagi.tv/playlist.m3u8`
2. **A Spor** - `https://trkvz-live.daioncdn.net/aspor/aspor.m3u8`
3. **ACL Cornhole TV** - `https://1815337252.rsc.cdn77.org/HLS/CORNHOLETV.m3u8`

If none of these work, the issue is with the player implementation, not the streams.
