# FlixSyncTV Multi-Platform Publishing Guide

## Overview

FlixSyncTV is configured to publish on:
- ✅ **Google Play** (Android)
- ✅ **Apple App Store** (iOS)
- ✅ **Roku Channel Store**
- ✅ **Amazon Fire TV**
- ✅ **PWA** (Web install)

CreatorHub is **desktop-only** (blocked on mobile devices).

---

## 1. Google Play (Android)

### Prerequisites
- Google Play Developer Account ($25 one-time fee)
- Android Studio installed

### Build Steps

```bash
cd /app/frontend

# Build the web app
yarn build

# Initialize Capacitor (if not done)
npx cap init FlixSyncTV com.flixsynctv.app

# Add Android platform
npx cap add android

# Copy web assets to Android
npx cap copy android

# Open in Android Studio
npx cap open android
```

### In Android Studio:
1. Build > Generate Signed Bundle/APK
2. Create new keystore (save securely!)
3. Build Android App Bundle (.aab)
4. Upload to Google Play Console

### Store Listing Requirements:
- App icon: 512x512 PNG
- Feature graphic: 1024x500 PNG
- Screenshots: Phone (2+), Tablet (optional), TV (required for TV)
- Short description: 80 chars max
- Full description: 4000 chars max

---

## 2. Apple App Store (iOS)

### Prerequisites
- Apple Developer Account ($99/year)
- Mac with Xcode installed

### Build Steps

```bash
cd /app/frontend

# Build the web app
yarn build

# Add iOS platform
npx cap add ios

# Copy web assets to iOS
npx cap copy ios

# Open in Xcode
npx cap open ios
```

### In Xcode:
1. Set Bundle Identifier: com.flixsynctv.app
2. Select Team (your Apple Developer account)
3. Product > Archive
4. Distribute App > App Store Connect

### Store Listing Requirements:
- App icon: 1024x1024 PNG (no transparency)
- Screenshots: iPhone 6.5", iPhone 5.5", iPad Pro
- App Preview videos (optional)
- Privacy Policy URL (required)
- Support URL (required)

---

## 3. Roku Channel Store

### Prerequisites
- Roku Developer Account (free)
- Roku device for testing

### Configuration
Files are in `/app/frontend/roku/`:
- `manifest` - Channel configuration
- `source/main.brs` - Main entry point

### Build Steps

1. **Create Direct Publisher Channel:**
   - Go to https://developer.roku.com
   - Create new channel > Direct Publisher
   - Enter your web app URL: `https://flixsynctv.com`

2. **Configure Channel:**
   ```
   Channel Name: FlixSyncTV
   Channel URL: https://flixsynctv.com
   Supported Features: Video Playback, Search
   ```

3. **Upload Assets:**
   - Channel poster: 540x405 PNG
   - Splash screen: 1920x1080 PNG
   - Channel icon: 336x210 PNG

4. **Submit for Review**

### Roku-Specific Requirements:
- HLS streaming support ✅ (already implemented)
- Remote control navigation (D-pad) ✅
- 10-foot UI optimization

---

## 4. Amazon Fire TV

### Prerequisites
- Amazon Developer Account (free)
- Fire TV device for testing

### Configuration
File: `/app/frontend/firetv/webapp.json`

### Build Steps

1. **Create Web App:**
   - Go to https://developer.amazon.com
   - Create new app > Web App
   - Platform: Fire TV

2. **Configure:**
   ```json
   {
     "url": "https://flixsynctv.com",
     "fullscreen": true,
     "orientation": "landscape"
   }
   ```

3. **Upload Assets:**
   - App icon: 512x512 PNG
   - Screenshots: 1920x1080 PNG (3+)
   - Feature banner: 1280x720 PNG

4. **Submit for Review**

### Fire TV-Specific Requirements:
- Alexa voice control (optional, configured)
- Remote control navigation ✅
- 10-foot UI optimization

---

## 5. PWA (Web Install)

Already configured! Users can install directly from the browser.

### Files:
- `/app/frontend/public/manifest.json` - PWA manifest
- `/app/frontend/public/sw.js` - Service worker

### Features:
- Installable on desktop and mobile
- Offline capability
- Push notifications (can be added)

---

## Platform Detection

The app automatically detects the platform and adapts:

```javascript
import { detectPlatform, PLATFORMS } from '@/utils/platformDetection';

const platform = detectPlatform();
// Returns: 'roku', 'firetv', 'android', 'ios', 'web', etc.
```

---

## TV Navigation

TV platforms use D-pad navigation. Components:

```javascript
import TVNavigation, { TVButton } from '@/components/TVNavigation';

<TVNavigation>
  <TVButton onClick={handleClick}>Watch Now</TVButton>
</TVNavigation>
```

---

## CreatorHub Desktop Restriction

CreatorHub is automatically blocked on mobile/tablet with a friendly message directing users to download the FlixSyncTV app.

Component: `/app/frontend/src/components/DesktopOnlyGuard.js`

---

## Quick Reference

| Platform | Account Cost | Review Time | Key Requirement |
|----------|-------------|-------------|-----------------|
| Google Play | $25 (once) | 1-7 days | Android App Bundle |
| App Store | $99/year | 1-3 days | Xcode Archive |
| Roku | Free | 1-2 weeks | Direct Publisher |
| Fire TV | Free | 1-7 days | Web App Config |
| PWA | Free | Instant | manifest.json |

---

## Support

For publishing issues, contact:
- Google Play: https://support.google.com/googleplay/android-developer
- Apple: https://developer.apple.com/support/
- Roku: https://developer.roku.com/support
- Amazon: https://developer.amazon.com/support
