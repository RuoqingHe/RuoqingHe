"""The turning cerebrum from LingCage-intro, talk.html V-1.

Port of brainSurf / brainGeom / brainDraw in src/lingcage-talk.js. A README
image has no canvas loop. Project the same geometry at regular yaw angles
and let SVG interpolate matching vertices and their depth cues in between.
All coordinates in the paths are in quarter pixels to keep the file small.
"""
from math import atan2, cos, exp, pi, sin, sqrt, tau

TURN = 24
SAMPLES = 24
SCALE = 4
RADIUS = 204 * .56

# Lateral surface map, from the frontal to the occipital pole (u) and
# inferior to superior margin (m). Name, intensity, line width, (u, m)…
SULCI = (
    ("central", 1, 1.4,
     (.56, .98), (.535, .72), (.50, .46), (.475, .22), (.44, .02)),
    ("precentral", .9, 1.15, (.47, .92), (.45, .62), (.415, .40)),
    ("precentral-2", .9, 1.15, (.405, .33), (.375, .12), (.335, .02)),
    ("postcentral", .9, 1.15,
     (.645, .95), (.61, .65), (.575, .40), (.555, .20), (.525, .08)),
    ("sup-frontal", .9, 1.15, (.08, .60), (.18, .655), (.30, .66), (.42, .64)),
    ("inf-frontal", .85, 1.1, (.17, .22), (.26, .265), (.36, .26)),
    ("intraparietal", .9, 1.15,
     (.60, .50), (.68, .42), (.78, .30), (.86, .18), (.895, .04), (.90, -.10)),
    ("lateral-fissure", 1, 2.2,
     (.19, -.27), (.25, -.33), (.30, -.30), (.42, -.22), (.55, -.14), (.66, -.06), (.74, .07)),
    ("fissure-asc", .85, 1.1, (.33, -.25), (.335, -.05)),
    ("fissure-hor", .8, 1, (.30, -.29), (.235, -.31)),
    ("sup-temporal", .9, 1.15,
     (.26, -.50), (.38, -.44), (.52, -.36), (.64, -.28), (.74, -.18), (.80, -.05)),
    ("inf-temporal", .85, 1.05, (.28, -.72), (.40, -.66), (.50, -.62)),
    ("inf-temporal-2", .85, 1.05, (.54, -.60), (.66, -.52), (.76, -.44)),
    ("parieto-occipital", .9, 1.15, (.86, .98), (.88, .84), (.90, .72)),
    ("lunate", .8, 1, (.90, -.04), (.94, -.20), (.92, -.36)),
    ("lat-occipital", .75, 1, (.84, -.28), (.90, -.37)),
    ("frontomarginal", .75, 1, (.04, .30), (.08, .15), (.06, .0)),
    ("orbital", .7, 1, (.06, -.20), (.12, -.30)),
    ("mid-frontal-a", .7, .95, (.22, .45), (.30, .48)),
    ("mid-frontal-b", .7, .95, (.12, .40), (.20, .43)),
    ("supramarginal", .75, 1, (.70, .20), (.74, .10), (.80, .14)),
    ("angular", .7, .95, (.78, -.02), (.84, .0)),
    ("subcentral", .7, .95, (.48, -.08), (.50, -.16)),
    ("occipitotemporal", .7, 1, (.30, -.85), (.50, -.82), (.70, -.74)),
    ("collateral", .65, .95, (.56, -.93), (.76, -.90), (.90, -.80)),
    ("sup-frontal-top", .7, .95, (.14, .84), (.30, .86), (.44, .84)),
    ("sup-parietal", .7, .95, (.70, .74), (.80, .70)),
)


def surface(side, u, m):
    """Two lobes with a flat medial cut, lateral fissure and temporal pole."""
    a, b = pi * u, pi * m / 2
    x, y, z = sin(a) * cos(b), sin(b), cos(a) * cos(b)
    r = (1 + .018 * sin(9 * a + 1.7 * side) * cos(7 * b + .6)
         + .012 * sin(13 * b + 3 * a))
    if u <= 1:
        f = max(.19, min(.74, u))
        fissure = -.27 + .36 * (f - .19) / .55 + .02 * sin(5 * f)
        groove = exp(-((m - fissure)**2 / .0045 + (u - f)**2 / .004))
        r -= groove * (.085 + .06 * exp(-(u - .22)**2 / .006))
        r += (.14 if m < fissure else .042) * exp(
            -((u - .30)**2 / .08 + (m + .50)**2 / .045))
        r -= .10 * exp(-((u - .13)**2 / .012 + (m + .36)**2 / .03))
        r += .035 * exp(-((u - .36)**2 / .03 + (m - .02)**2 / .03))
    r *= 1 - .16 * max(0, z) * max(0, -y)
    x *= .5 * r * (1 - .11 * z - .07 * z**2)
    return (side * (.28 + max(x, -.25)),
            .62 * r * y * (.78 if y < 0 else 1), r * z)


def spline(controls):
    """Catmull–Rom with six samples per span."""
    pts = [controls[0], *controls, controls[-1]]
    for i in range(len(controls) - 1):
        for j in range(6):
            t = j / 6
            yield tuple(b + .5 * t * (c - a + t * (
                2*a - 5*b + 4*c - d + t * (3*(b - c) + d - a)))
                for a, b, c, d in zip(*pts[i:i+4]))
    yield controls[-1]


def geometry():
    """Build once in 3-D so every branch and probe stays fixed to the lobe."""
    lines, probes, lobes = [], [], []
    seed = 20261009

    def rand():
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        return seed / 2**32

    def trace(points, weight, width, jitter):
        phase = rand() * 6.28
        path = [surface(side, u + jitter * sin(11*i + phase) / 2,
                        max(-.99, min(.995, m + jitter * sin(7*i + phase*1.3))))
                for i, (u, m) in enumerate(points)]
        lines.append((path, weight, width))

    for side in (-1, 1):
        for i in range(5):
            lines.append(([surface(side, j / 30, -.7 + .35*i)
                           for j in range(31)], .13, .7))
        for i in range(6):
            lines.append(([surface(side, (i + .5) / 6, -.98 + 1.96*j / 16)
                           for j in range(17)], .13, .7))
        for _, weight, width, *points in SULCI:
            curve = list(spline([(u + (rand() - .5) * .012,
                                  m + (rand() - .5) * .025) for u, m in points]))
            branches = 1 + int(rand() * 3)
            trace(curve, weight, width, .012)
            for _ in range(branches):
                i = 1 + int(rand() * (len(curve) - 2))
                u, m = curve[i]
                angle = atan2(curve[i+1][1] - m, curve[i+1][0] - u)
                angle += (1 if rand() < .5 else -1) * (1.1 + rand() * .9)
                length, curl = .03 + rand() * .05, (rand() - .5) * 3
                trace([(u + cos(angle + curl*t) * length*t * .55,
                        m + sin(angle + curl*t) * length*t * 1.1)
                       for t in (0, .25, .5, .75, 1)], .72, .9, .004)

        # Superior margin of the longitudinal fissure at the medial cut.
        rim = []
        for j in range(41):
            a = pi * j / 40
            z = cos(a)
            for _ in range(4):
                x = -.5 / (1 - .11*z - .07*z*z)
                r = sqrt(1 - x*x)
                z = r * cos(a)
            rim.append(surface(side, (atan2(x, z) % tau) / pi,
                               2 * atan2(r * sin(a), sqrt(x*x + z*z)) / pi))
        lines.append((rim, .5, .9))
        for _ in range(11):
            probes.append((surface(side, .08 + rand()*.84, -.7 + rand()*1.5),
                           rand() * 4.8))
        lobes.append([surface(side, i / 14, -.995 + 1.99*j / 12)
                      for i in range(28) for j in range(13)])
    return lines, probes, lobes


def camera(frame):
    # Close the small tilt oscillation at the end of each turn.
    yaw = tau * frame / SAMPLES
    pitch = .32 + .05 * sin(yaw)
    cy, sy, cp, sp = cos(yaw), sin(yaw), cos(pitch), sin(pitch)

    def project(point):
        x, y, z = point
        depth = x * sy + z * cy
        return (round(RADIUS * SCALE * (x * cy - z * sy)),
                round(RADIUS * SCALE * (depth * sp - y * cp)),
                y * sp + depth * cp)

    return project


def outline(projected):
    # One translucent, top-lit silhouette per lobe in place of hundreds
    # of animated faces. Corresponding support directions keep the number
    # and winding of the vertices constant, even when seen end-on.
    for i in range(64):
        x, y = cos(tau*i / 64), sin(tau*i / 64)
        yield max(projected, key=lambda p: x*p[0] + y*p[1])


def path(points, close=False):
    return "M" + " ".join(f"{x} {y}" for x, y, _ in points) + ("Z" if close else "")


def brain_svg():
    """Emit a continuous turn, plus the same artwork at rest for reduced motion."""
    cameras = [camera(i) for i in range(SAMPLES)]
    lines, probes, lobes = geometry()
    still, motion = [], []

    def shape(tag, attrs, **tracks):
        # A three-quarter view also works when the browser ignores SMIL.
        base = " ".join(f'{key}="{values[SAMPLES // 8]}"'
                        for key, values in tracks.items())
        start = f'<{tag} {attrs} {base}'
        still.append(start + '/>')
        motion.append(start + '>')
        for key, values in tracks.items():
            samples = ";".join([*values, values[0]])
            motion.append(f'<animate attributeName="{key}" dur="{TURN}s" '
                          f'repeatCount="indefinite" values="{samples}"/>')
        motion.append(f'</{tag}>')

    for lobe in lobes:
        shape("path", 'fill="url(#glass)" stroke-opacity=".11" stroke-width="3"',
              d=[path(outline(list(map(project, lobe))), True) for project in cameras])

    for points, intensity, width in lines:
        # Short runs can fade independently as they turn to the far side.
        for start in range(0, len(points) - 1, 8):
            segment = points[start:start+9]
            views = [list(map(project, segment)) for project in cameras]
            depth = [(v[0][2] + v[-1][2]) / 2 for v in views]
            shape("path", f'fill="none" stroke-width="{width*SCALE:g}"',
                  d=[path(v) for v in views],
                  opacity=[f'{intensity * (.55 + .9*z/2.3):.2f}' for z in depth])

    for point, phase in probes:
        coords = [project(point) for project in cameras]
        shape("circle", f'r="7" stroke="none" class="via" '
              f'style="animation-delay:{-phase*1.3:.2f}s"',
              cx=[str(x) for x, _, _ in coords], cy=[str(y) for _, y, _ in coords],
              opacity=[f'{.65 + .7*z/2.3:.2f}' for _, _, z in coords])

    return "\n".join([
        f'<g id="brain3d" transform="scale({1/SCALE})" stroke="currentColor" '
        'fill="currentColor" stroke-linejoin="round" stroke-linecap="round">',
        '<g class="turn">', *motion, '</g>',
        '<g class="still" display="none">', *still, '</g>', '</g>'])
