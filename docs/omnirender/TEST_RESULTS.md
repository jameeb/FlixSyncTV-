# Measured results (Dec 22, 2026; 2 CPU cores, no graphics card)
- Lite/Core, recovery, race and attack suite: 58 of 58, three runs in a row, on real MongoDB 7 (GitHub, throwaway database, no production data).
- Film: 60 s, six scenes, 1280x720 at 24 fps, sound, two render machines on one computer: 434 s for 1,440 frames (3.32 frames/s), no retries.
- Two machines vs one on the same computer, 72 frames: 33 s vs 43 s.
- Short size tests that ran: 720p30 (15 frames), 1080p24 (12), 1080p60 (12), 3840x2160 (4 frames, 0.05 frames/s).
- Switched on: 720p at 24/30, 1080p at 24. The 4K and 60 fps clips were too short to count as supported.
- Not tested: more than one physical computer, a real network.
