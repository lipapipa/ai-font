"""Bounded safety checks for the Latin/Russian alphabet and digits."""
from copy import deepcopy
from dataclasses import dataclass

try:
    import pathops
except ImportError:
    pathops = None


@dataclass(frozen=True)
class Shape:
    ink: float
    parts: int
    holes: int


def measure(glyph, em):
    if pathops is None or len(glyph.coordinates) > 1600:
        return None
    try:
        path = pathops.Path()
        glyph.draw(path.getPen(), None)
        path.simplify()
        # Ignore specks smaller than the square of 0.8% em.
        directions = [c.clockwise for c in path.contours if c.area >= (.008 * em)**2]
        return Shape(path.area, directions.count(False), directions.count(True))
    except (ValueError, RuntimeError, pathops.PathOpsError):
        return None


def protected_edit(glyph, scale, em, edit, stats, *, counter=False, original=None):
    """Retry a weaker effect if it breaks a stroke or cancels an earlier weight edit."""
    before = measure(glyph, em)
    if not before or not before.ink:
        stats['unchecked'] = True
        return edit(glyph, scale, em, stats), None
    for attempt in range(4):
        trial = deepcopy(glyph)
        local = {}
        value = 1 + (scale - 1) / (2 ** attempt) if attempt else scale
        count = edit(trial, value, em, local)
        if not count:
            stats.update(local)
            break
        after = measure(trial, em)
        if not after or (after.parts, after.holes) != (before.parts, before.holes):
            continue
        if (after.ink - before.ink) * (value - 1) * (-1 if counter else 1) <= 0:
            continue
        if counter and original:
            delta = before.ink - original.ink
            if abs(delta) > 1 and (after.ink-original.ink) / delta < .15:
                continue
        glyph.__dict__.clear()
        glyph.__dict__.update(trial.__dict__)
        stats.update(local)
        if attempt:
            stats['guard_retries'] = attempt
            stats['limited' if counter else 'weight_limited'] = 1
        return count, before
    if attempt or count:
        stats.update(guard_rejected=True, effective_scale=1.,
                     skip_reason='Риск слияния, разрыва или потери эффекта')
        stats['skipped' if counter else 'weight_limited'] = 1
    return 0, before
