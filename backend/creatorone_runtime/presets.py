"""CreatorOne runtime standards (Jamee, Dec 21 2026) and the segment planner.

Formats and target runtimes:
  micro_episode       10 min
  half_hour_episode   22 min   (about 2-3 micro episodes)
  one_hour_episode    45-60 min (about 5-6 micro episodes)
  short_film          10-60 min
  feature_film        80-90+ min (about 13-20+ segments)

A project is never generated in one pass. It is planned as segments (the unit that is joined,
replaced and regenerated) and each segment as shots (the unit the video generator makes, sized to
the generator's longest clip). 10 minutes is a segment size for episodes, never a cap on output.
"""
import math

MIN = 60.0

FORMATS = {
    'micro_episode': {
        'label': 'Micro episode', 'default_minutes': 10, 'min_minutes': 10, 'max_minutes': 10,
        'segment': 'micro', 'segment_count': (1, 1), 'tolerance_seconds': 15,
    },
    'half_hour_episode': {
        'label': 'Standard half-hour episode', 'default_minutes': 22, 'min_minutes': 22, 'max_minutes': 22,
        'segment': 'micro', 'segment_count': (2, 3), 'tolerance_seconds': 30,
    },
    'one_hour_episode': {
        'label': 'Standard one-hour episode', 'default_minutes': 45, 'min_minutes': 45, 'max_minutes': 60,
        'segment': 'micro', 'segment_count': (5, 6), 'tolerance_seconds': 60,
    },
    'short_film': {
        'label': 'Short film', 'default_minutes': 20, 'min_minutes': 10, 'max_minutes': 60,
        'segment': 'micro', 'segment_count': (1, 6), 'tolerance_seconds': 30,
    },
    'feature_film': {
        # 80-90+ minutes: no upper limit is imposed; segment count grows past 20 for longer cuts.
        'label': 'Standard feature film', 'default_minutes': 90, 'min_minutes': 80, 'max_minutes': None,
        'segment': 'feature_segment', 'segment_count': (13, None), 'tolerance_seconds': 90,
    },
}

# Segment sizing. A micro segment is a 10-minute micro episode (stacked 2-3 for 22 min, 5-6 for 45-60 min).
# Feature segments: a 90-minute feature in 13 segments is about 7 minutes each; longer features add segments.
SEGMENT_MAX_SECONDS = {'micro': 11 * MIN, 'feature_segment': 7 * MIN}

ALIASES = {
    'micro': 'micro_episode', 'half_hour': 'half_hour_episode', 'one_hour': 'one_hour_episode',
    'hour': 'one_hour_episode', 'short': 'short_film', 'feature': 'feature_film', 'movie': 'feature_film',
    # Older FlixSyncTV Movie Mode preset names
    'medium': 'half_hour_episode', 'long': 'one_hour_episode', 'full_movie': 'feature_film',
}


class RuntimeStandardError(ValueError):
    pass


def resolve_format(name):
    key = ALIASES.get(name, name)
    if key not in FORMATS:
        raise RuntimeStandardError('Unknown format %r. Use one of: %s' % (name, ', '.join(FORMATS)))
    return key


def validate_runtime(fmt, minutes=None):
    """Return the target runtime in seconds, checked against the standard for this format."""
    key = resolve_format(fmt)
    spec = FORMATS[key]
    m = float(spec['default_minutes'] if minutes is None else minutes)
    if m < spec['min_minutes'] - 1e-9:
        raise RuntimeStandardError('%s runs at least %s minutes (asked %s).' % (spec['label'], spec['min_minutes'], m))
    if spec['max_minutes'] is not None and m > spec['max_minutes'] + 1e-9:
        raise RuntimeStandardError('%s runs at most %s minutes (asked %s).' % (spec['label'], spec['max_minutes'], m))
    return key, m * MIN


def segment_count(fmt, target_seconds, segments=None):
    key = resolve_format(fmt)
    spec = FORMATS[key]
    lo, hi = spec['segment_count']
    if segments is not None:
        n = int(segments)
        if n < lo or (hi is not None and n > hi):
            raise RuntimeStandardError('%s takes %s segments (asked %d).' % (
                spec['label'], ('%d-%d' % (lo, hi)) if hi else ('%d or more' % lo), n))
        return n
    n = max(lo, math.ceil(target_seconds / SEGMENT_MAX_SECONDS[spec['segment']] - 1e-9))
    if hi is not None:
        n = min(n, hi)
    return n


def split_even(total, n, quantum):
    """Split total seconds into n parts that are whole multiples of quantum (one frame), summing exactly."""
    units = int(round(total / quantum))
    base, extra = divmod(units, n)
    return [(base + (1 if i < extra else 0)) * quantum for i in range(n)]


def plan_lengths(fmt, minutes=None, segments=None, shot_max_seconds=10.0, fps=24):
    """Segment and shot lengths (seconds, frame-exact) for a project of this format."""
    key, target = validate_runtime(fmt, minutes)
    n = segment_count(key, target, segments)
    frame = 1.0 / fps
    seg_lengths = split_even(target, n, frame)
    plan = []
    for sl in seg_lengths:
        shots = max(1, math.ceil(sl / shot_max_seconds - 1e-9))
        plan.append({'seconds': round(sl, 6), 'shots': [round(s, 6) for s in split_even(sl, shots, frame)]})
    return key, target, plan


def describe():
    out = []
    for k, s in FORMATS.items():
        lo, hi = s['segment_count']
        out.append({'id': k, 'label': s['label'], 'default_minutes': s['default_minutes'],
                    'min_minutes': s['min_minutes'], 'max_minutes': s['max_minutes'],
                    'segments': ('%d' % lo if hi == lo else ('%d-%d' % (lo, hi) if hi else '%d+' % lo)),
                    'tolerance_seconds': s['tolerance_seconds']})
    return out
