"""Recognize repeated rectangular modules without guessing from family names."""
from fontTools.pens.ttGlyphPen import TTGlyphPen


def compact_module(font):
    table = font['glyf']
    if 'pixel' not in table:
        return None
    glyph = table['pixel']
    if glyph.numberOfContours < 2:
        return None
    lo, hi, bottom, top = glyph.xMin, glyph.xMax, glyph.yMin, glyph.yMax
    corners = [(lo, bottom), (hi, bottom), (hi, top), (lo, top)]
    if hi <= lo or top <= bottom:
        return None
    start = 0
    for end in glyph.endPtsOfContours:
        points = list(glyph.coordinates[start:end+1])
        on = [p for i,p in enumerate(points,start) if glyph.flags[i]&1]
        # All quadratic controls must travel monotonically along each
        # edge, with on-curve corners and identical orientation.
        if not set(corners).issubset(on) or points[0] != corners[0]:
            return None
        side = 0
        for a,b in zip(points,points[1:]+points[:1]):
            if a == b:
                continue
            if side >= 4:
                return None
            x,y = corners[side]
            u,v = corners[(side+1)%4]
            if ((u-x)*(b[1]-y) != (v-y)*(b[0]-x) or
                (b[0]-a[0])*(u-x)+(b[1]-a[1])*(v-y) <= 0):
                return None
            if b == (u,v):
                side += 1
        if side != 4:
            return None
        start = end+1
    # Reducing repeated windings is safe only in a font entirely made of
    # positively translated copies of this one primitive.
    for name in font.getGlyphOrder():
        g = table[name]
        if g.numberOfContours > 0 and name != 'pixel':
            return None
        if g.isComposite() and any(c.getComponentInfo()[1][:4] != (1,0,0,1) for c in g.components):
            return None
    pen = TTGlyphPen(None)
    pen.moveTo(corners[0])
    for pt in corners[1:]:
        pen.lineTo(pt)
    pen.closePath()
    table['pixel'] = pen.glyph()
    table['pixel'].recalcBounds(table)
    return hi-lo,top-bottom
