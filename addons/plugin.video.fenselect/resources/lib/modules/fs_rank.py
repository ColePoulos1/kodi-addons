"""Local autoplay policy. Rank eligible files before applying explicit pins."""
from math import isfinite


def _positive(value):
    try:
        value = float(value)
        return value if isfinite(value) and value > 0 else 0
    except (TypeError, ValueError, OverflowError):
        return 0


def rate(source, seconds):
    """Decimal MB/min and confidence. Legacy display sizes are rounded GiB."""
    kind = source.get('fs_size')
    if not seconds or kind in ('unknown', 'aggregate'):
        return 0, 0
    if not kind and source.get('package'):
        return 0, 0
    size = _positive(source.get('fs_bytes')) if kind else _positive(source.get('size')) * 2**30
    if not size:
        return 0, 0
    return size * 60 / seconds / 1e6, 1 if kind == 'exact' else .5


def _size_score(value, profile):
    # AppliancePlayback.cpp calibration, normalized to H.264 WEB 1080p.
    short = max(0, 1 - value / 26)
    if profile == 2:
        return -1 - 2 * short if short else 1 - min(2, (value - 26) / 69)
    if profile == 1:
        return min(1, value / 95) - 2 * short
    # Break plateau ties toward the leaner file without outweighing source tags.
    return min(1, value / 55) - short - min(.05, max(0, value - 55) / 1000)


def rank(sources, meta, profile, preferred):
    """Stable sort retains upstream order on ties and leaves the manual list intact."""
    seconds = _positive(meta.get('ep_duration')) or _positive(meta.get('duration'))
    animation = 'animation' in str(meta.get('genre', '')).lower()
    content = .45 if animation and seconds <= 1800 else .85 if animation else 1
    weights = [(tag, .12 / 2**i) for i, tag in enumerate(preferred or ())]

    def score(source):
        tags = source.get('extraInfo') or ''
        bluray = 'BLURAY' in tags or 'REMUX' in tags
        scale = {'4K': 1.9, '720p': .65, 'SD': .65}.get(source.get('quality'), 1)
        scale *= 1.6 if 'REMUX' in tags else 1.05 if bluray else 1
        if 'HEVC' in tags or 'AV1' in tags or 'VP9' in tags:
            scale *= .75
        if 'restor' in str(source.get('name', '')).lower():
            scale *= 1.3
        value, confidence = rate(source, seconds)
        quality = _size_score(value / (scale * content), profile) * confidence
        if bluray:
            quality += .15
        if meta.get('fs_hdr') and '[B]HDR[/B]' in tags:
            quality += .1
        return quality + sum(weight for tag, weight in weights if tag in tags)

    return sorted(sources, key=score, reverse=True)
