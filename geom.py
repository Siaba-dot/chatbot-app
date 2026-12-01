"""📐 Plokštumos geometrija (0 sluoksnis): daugiakampių apkirpimas ir plotas. Naudoja 3D efektai ir akcentai."""


def clip_poly(poly, W, H):
    """Sutherland–Hodgman: daugiakampis apkerpamas stačiakampiu [0,W]x[0,H]."""
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            if inside(b):
                if not inside(a):
                    out.append(inter(a, b))
                out.append(b)
            elif inside(a):
                out.append(inter(a, b))
        return out

    def ix(x0):
        return lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / ((b[0] - a[0]) or 1e-9))

    def iy(y0):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / ((b[1] - a[1]) or 1e-9), y0)
    for ins, it in ((lambda p: p[0] >= 0, ix(0)), (lambda p: p[0] <= W, ix(W)),
                    (lambda p: p[1] >= 0, iy(0)), (lambda p: p[1] <= H, iy(H))):
        poly = clip(poly, ins, it)
        if not poly:
            return []
    return poly


def poly_area(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
