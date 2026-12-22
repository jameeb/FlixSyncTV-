"""CreatorOne long-form runtime: episodes and films at full runtime, built from joined segments.

Formats (Jamee's runtime standards, Dec 21 2026): micro episode 10 min, half-hour 22 min, one-hour 45-60 min,
short film 10-60 min, feature 80-90+ min. See presets.py. Shared by CreatorOne Cinema Studios, the FlixSyncTV
backend and the CreatorOne Video Model / VideoAgent pipeline.
"""
from . import presets, project, continuity, generator, performance, recovery, sound, subtitles, pipeline, qc  # noqa: F401

__version__ = '1.0.0'
