"""Draws the 3D view with the graphics card: real camera, soft shadows, wood, fabric and tiles.

The picture is drawn off screen and then painted like any other picture, so the same code shows it in the window,
saves it as a file, and works without a visible window. If the computer has no usable OpenGL, :func:`available` says no
and the program shows the simple drawing in ``view3d.py`` instead.

World coordinates: centimetres, x to the right, y **up the page** (the plan's y turned around), z up.
"""
from __future__ import annotations

import math
from array import array
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QSize
from PySide6.QtGui import (QGuiApplication, QImage, QMatrix4x4, QOffscreenSurface, QOpenGLContext, QSurfaceFormat,
                           QVector3D)
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QOpenGLShader,
                              QOpenGLShaderProgram, QOpenGLVertexArrayObject)
from shiboken6 import VoidPtr

from furniture3d import GLASS, Part, triangles

GL_TRIANGLES, GL_FLOAT = 0x0004, 0x1406
GL_DEPTH_TEST, GL_BLEND, GL_TEXTURE_2D = 0x0B71, 0x0BE2, 0x0DE1
GL_CLEAR_ALL, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE = 0x4100, 0x0302, 0x0303, 1
GL_TEXTURE0, GL_R32F, GL_RGBA8 = 0x84C0, 0x822E, 0x8058
SHADOW_SIZE = 2048
CUT = 7.0
"""Height in cm of a wall that is hidden because it stands in the way."""

VERTEX = '''#version 330 core
layout(location=0) in vec3 aSign; layout(location=1) in vec3 aDir; layout(location=2) in vec3 aNormal;
layout(location=3) in vec3 iPos; layout(location=4) in vec3 iHalf; layout(location=5) in vec4 iColor;
layout(location=6) in vec4 iShape; layout(location=7) in vec4 iWall;
uniform mat4 uView; uniform vec3 uEye; uniform float uPost; uniform float uOpen;
out vec3 vWorld; out vec3 vNormal; out vec3 vLocal; flat out vec3 vHalf; flat out vec4 vColor; flat out float vUid;
void main() {
    float r = iShape.x, c = cos(iShape.z), s = sin(iShape.z);
    vec3 p = aSign * (iHalf - vec3(r)) + aDir * r;
    if (uPost > .5) { p.z = aSign.z * iHalf.z; p.xy *= mix(1., iShape.y, aSign.z * .5 + .5); }
    vLocal = p; vHalf = iHalf; vColor = iColor; vUid = iWall.w;
    vec3 w = vec3(iPos.x + c * p.x - s * p.y, -(iPos.y + s * p.x + c * p.y), iPos.z + p.z);
    vNormal = vec3(c * aNormal.x - s * aNormal.y, -(s * aNormal.x + c * aNormal.y), aNormal.z);
    // A wall seen from its back is in the way: only its lowest part is drawn
    bool hidden = uOpen > .5 && iWall.z > .5 && dot(vec2(iWall.x, -iWall.y), uEye.xy - vec2(iPos.x, -iPos.y)) < 0.;
    if (hidden) w.z = min(w.z, CUT);
    vWorld = w; gl_Position = uView * vec4(w, 1.);
    if (hidden && iPos.z - iHalf.z > CUT - 1.) gl_Position = vec4(2., 2., 2., 1.);      // a window in it: gone
}'''.replace('CUT', f'{CUT:.1f}')

NOISE = '''
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float grain(vec2 p) { return noise(p * vec2(.035, .9)) * .6 + noise(p * vec2(.09, 2.6)) * .4; }
'''

LIGHT = '''
uniform vec3 uEye; uniform vec3 uSun; uniform mat4 uSunView; uniform sampler2D uShadow; uniform float uSoft;
float sunlight(vec3 world, vec3 n) {
    vec4 q = uSunView * vec4(world + n * 1.6, 1.); vec3 c = q.xyz / q.w * .5 + .5;
    if (c.x < 0. || c.x > 1. || c.y < 0. || c.y > 1.) return 1.;
    float lit = 0., turn = hash(gl_FragCoord.xy * .731) * 6.283;
    for (int i = 0; i < 16; i++) { float a = float(i) * 2.39996 + turn, d = sqrt((float(i) + .5) / 16.) * uSoft;
        lit += texture(uShadow, c.xy + vec2(cos(a), sin(a)) * d).r + .0006 > c.z ? 1. : 0.; }
    return lit / 16.;
}
vec3 shade(vec3 base, vec3 n, vec3 world, float gloss, float wrap) {
    vec3 v = normalize(uEye - world), h = normalize(v + uSun);
    float d = max(0., (dot(n, uSun) + wrap) / (1. + wrap)), lit = d > 0. ? sunlight(world, n) : 0.;
    vec3 sky = mix(vec3(.50, .46, .42), vec3(.66, .70, .76), n.z * .5 + .5) + .05 * vec3(n.x);
    vec3 c = base * (sky * .88 + vec3(1.0, .945, .86) * d * lit * .62);
    float f = pow(1. - max(0., dot(n, v)), 4.);
    return c + gloss * (pow(max(0., dot(n, h)), 60.) * lit * .7 + f * .22);
}
vec3 finish(vec3 c) { c = c / (1. + max(0., max(c.r, max(c.g, c.b)) - .92)); return pow(max(c, 0.), vec3(1. / 1.06)); }
'''

FRAGMENT = '#version 330 core\n' + NOISE + LIGHT + '''
in vec3 vWorld; in vec3 vNormal; in vec3 vLocal; flat in vec3 vHalf; flat in vec4 vColor; flat in float vUid;
uniform float uSelected; uniform float uGlass; out vec4 color;
void main() {
    vec3 n = normalize(vNormal), v = normalize(uEye - vWorld), base = vColor.rgb; int mat = int(vColor.a + .5); float gloss = .02, wrap = .1;
    if (dot(n, v) < 0. && mat == 6) n = -n;
    if (uGlass > .5) { float f = pow(1. - abs(dot(n, v)), 3.); color = vec4(mix(base, vec3(1), .35), .16 + .4 * f); return; }
    if (mat == 1) { vec3 h = vHalf; vec2 g = h.x >= h.y && h.x >= h.z ? vec2(vLocal.x, vLocal.y + vLocal.z) : h.y >= h.z ? vec2(vLocal.y, vLocal.x + vLocal.z) : vec2(vLocal.z, vLocal.x + vLocal.y);
        base *= .87 + .24 * grain(g + vHalf.xy * 7.); gloss = .08; }
    else if (mat == 2) { vec3 q = vWorld * 1.7; base *= .93 + .09 * noise(q.xy + q.z) + .05 * noise(vWorld.xy * .12); wrap = .35; gloss = 0.; }
    else if (mat == 3) { gloss = .55; }
    else if (mat == 5) { gloss = .38; }
    else if (mat == 6) { base *= .82 + .3 * noise(vWorld.xy * .4); wrap = .5; }
    else if (mat == 7) { float s = 1. + .10 * n.z; color = vec4(finish(mix(base, shade(base, n, vWorld, 0., .5), .28) * s), 1.); return; }
    else if (mat == 8) { vec3 r = reflect(-v, n); base = mix(vec3(.62, .60, .57), vec3(.86, .92, .97), smoothstep(-.5, .6, r.z)); color = vec4(base, 1.); return; }
    vec3 c = shade(base, n, vWorld, gloss, wrap);
    if (uSelected > .5 && abs(vUid - uSelected) < .1) c = mix(c, vec3(.35, .63, 1.), .42);
    color = vec4(finish(c), 1.);
}'''

FLOOR_VERTEX = '''#version 330 core
layout(location=0) in vec3 aPos; layout(location=1) in float aMat; uniform mat4 uView; out vec3 vWorld; flat out float vMat;
void main() { vWorld = vec3(aPos.x, -aPos.y, aPos.z); vMat = aMat; gl_Position = uView * vec4(vWorld, 1.); }'''

FLOOR_FRAGMENT = '#version 330 core\n' + NOISE + LIGHT + '''
in vec3 vWorld; flat in float vMat; out vec4 color;
float line(float x, float width) { float w = fwidth(x) + 1e-4; float d = min(fract(x), 1. - fract(x)); return 1. - smoothstep(width, width + w, d) * 1.; }
vec3 planks(vec2 p, vec3 base, float width, float len) {
    float row = floor(p.y / width), x = p.x / len + hash(vec2(row, 3.)) * 5., board = floor(x); float k = hash(vec2(board, row));
    vec3 c = base * (.90 + .15 * k) * (.90 + .16 * grain(p + k * 400.));
    return c * (1. - .26 * max(line(p.y / width, .010), line(x, .0014))); }
void main() {
    int m = int(vMat + .5); vec2 p = vWorld.xy; vec3 c; float gloss = .07;
    if (m == 10) c = planks(p, vec3(.86, .71, .52), 15., 150.);
    else if (m == 11) c = planks(p, vec3(.50, .34, .23), 15., 150.);
    else if (m == 12) { float col = floor(p.x / 45.), f = fract(p.x / 45.); float side = mod(col, 2.) * 2. - 1.; float y = p.y + side * (f - .5) * 45.; float row = floor(y / 11.), k = hash(vec2(col, row));
        c = vec3(.80, .64, .45) * (.84 + .26 * k) * (.9 + .16 * grain(vec2(p.x + p.y * side, p.y - p.x * side) + k * 300.)); c *= 1. - .32 * max(line(y / 11., .015), line(p.x / 45., .004)); }
    else if (m == 13) { vec2 g = p / 40.; float k = hash(floor(g)); c = vec3(.88, .89, .89) * (.95 + .06 * k) * (.97 + .05 * noise(p * .06)); c = mix(c, vec3(.68), max(line(g.x, .008), line(g.y, .008))); gloss = .2; }
    else if (m == 14) { vec2 g = p / vec2(60., 40.); g.x += mod(floor(g.y), 2.) * .5; float k = hash(floor(g)); c = vec3(.31, .335, .36) * (.8 + .4 * k) * (.85 + .3 * noise(p * .1)); c = mix(c, vec3(.20), max(line(g.x, .006), line(g.y, .008))); gloss = .12; }
    else if (m == 15) { c = vec3(.74, .69, .61) * (.86 + .16 * noise(p * 1.9) + .1 * noise(p * .06)); gloss = 0.; }
    else { c = vec3(.74, .735, .715) * (.9 + .14 * noise(p * .022) + .05 * noise(p * .4)); gloss = .06; }
    color = vec4(finish(shade(c, vec3(0, 0, 1), vWorld, gloss, .1)), 1.);
}'''

BLOB_VERTEX = '''#version 330 core
layout(location=0) in vec3 aSign; layout(location=3) in vec3 iPos; layout(location=4) in vec3 iHalf; layout(location=6) in vec4 iShape;
uniform mat4 uView; out vec2 vP; flat out vec2 vHalf; flat out float vDark;
void main() { vHalf = iHalf.xy; vDark = iShape.y; vP = aSign.xy * (iHalf.xy + iHalf.z); float c = cos(iShape.z), s = sin(iShape.z);
    gl_Position = uView * vec4(iPos.x + c * vP.x - s * vP.y, -(iPos.y + s * vP.x + c * vP.y), iPos.z, 1.); }'''
BLOB_FRAGMENT = '''#version 330 core
in vec2 vP; flat in vec2 vHalf; flat in float vDark; out vec4 color;
void main() { vec2 q = abs(vP) - vHalf + 5.; float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.); float a = 1. - smoothstep(-5., 21., d); color = vec4(0., 0., 0., a * a * vDark); }'''

SHADOW_FRAGMENT = '''#version 330 core
out vec4 color; void main() { color = vec4(gl_FragCoord.z, 0., 0., 1.); }'''


@dataclass
class Scene3D:
    """What the 3D view shows.

    Attributes:
        floors: ``(corners in the plan, number of the floor material)`` per room.
        parts: Every shape.
        blobs: Soft shade on the floor under furniture and along walls: ``(x, y, z, width, depth, turned, darkness)``.
        picks: ``(uid, x, y, width, depth, turned, height)`` per piece, to find what was clicked.
        bounds: ``(x0, y0, x1, y1)`` in the plan.
        top: Height of the tallest thing.
    """

    floors: list[tuple[list[tuple[float, float]], int]] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)
    blobs: list[tuple[float, ...]] = field(default_factory=list)
    picks: list[tuple[float, ...]] = field(default_factory=list)
    bounds: tuple[float, float, float, float] = (0.0, 0.0, 100.0, 100.0)
    top: float = 250.0


@dataclass
class Camera:
    """Where the picture is seen from: around the rooms, or from eye height inside them."""

    yaw: float = 28.0
    pitch: float = 46.0
    zoom: float = 1.0
    shift: tuple[float, float] = (0.0, 0.0)
    walking: bool = False
    at: tuple[float, float] = (0.0, 0.0)
    look: float = -4.0

    def forward(self) -> QVector3D:
        """The direction the camera looks in."""
        a, p = math.radians(self.yaw), math.radians(self.look if self.walking else -self.pitch)
        return QVector3D(math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p))

    def matrices(self, scene: Scene3D, w: float, h: float) -> tuple[QMatrix4x4, QVector3D]:
        """The view for a picture of this shape, and the position of the eye."""
        aspect, f = w / max(h, 1), self.forward()
        up = QVector3D(0, 0, 1)
        if not self.walking and self.pitch > 88:
            up = QVector3D(math.sin(math.radians(self.yaw)), math.cos(math.radians(self.yaw)), 0)
        m = QMatrix4x4()
        if self.walking:
            eye = QVector3D(self.at[0], self.at[1], 160)
            m.perspective(62 if aspect > 1 else 78, aspect, 4, 6000)
        else:
            x0, y0, x1, y1 = scene.bounds
            mid = QVector3D((x0 + x1) / 2 + self.shift[0], -(y0 + y1) / 2 + self.shift[1], 30)
            right = QVector3D.crossProduct(f, up).normalized()
            over = QVector3D.crossProduct(right, f)
            fov = 32.0
            ty = math.tan(math.radians(fov / 2))
            tx, dist = ty * aspect, 200.0
            centre = QVector3D((x0 + x1) / 2, -(y0 + y1) / 2, 30)
            for x in (x0 - 12, x1 + 12):                      # just far enough away to see every corner
                for y in (-y0 + 12, -y1 - 12):
                    for z in (0.0, scene.top):
                        q = QVector3D(x, y, z) - centre
                        near = -QVector3D.dotProduct(q, f)
                        dist = max(dist, abs(QVector3D.dotProduct(q, right)) / tx + near,
                                   abs(QVector3D.dotProduct(q, over)) / ty + near)
            tops = [(QVector3D.dotProduct(q, over) / (dist - QVector3D.dotProduct(q, -f)))
                    for x in (x0, x1) for y in (-y0, -y1) for z in (0.0, scene.top)
                    for q in (QVector3D(x, y, z) - centre,)]
            mid = mid + over * ((max(tops) + min(tops)) / 2 * dist)      # as much room above as below
            dist = dist * 1.05 / self.zoom
            eye = mid - f * dist
            m.perspective(fov, aspect, max(5.0, dist * 0.05), dist * 3 + 4000)
        m.lookAt(eye, eye + f, up)
        return m, eye

    def ray(self, scene: Scene3D, w: float, h: float, x: float, y: float) -> tuple[QVector3D, QVector3D]:
        """The line from the eye through a point in the picture."""
        m, eye = self.matrices(scene, w, h)
        back, _ = m.inverted()
        far = back.map(QVector3D(2 * x / w - 1, 1 - 2 * y / h, 0.9))
        return eye, (far - eye).normalized()


def pick(scene: Scene3D, camera: Camera, w: float, h: float, x: float, y: float) -> int | None:
    """The piece of furniture at a point in the picture, or ``None``."""
    eye, d = camera.ray(scene, w, h, x, y)
    best, found = 1e9, None
    for uid, cx, cy, fw, fd, rot, top in scene.picks:
        a = math.radians(rot)
        c, s = math.cos(a), math.sin(a)
        ox, oy, dx, dy = eye.x() - cx, -eye.y() - cy, d.x(), -d.y()       # back to the plan, then turned with the piece
        o = (ox * c + oy * s, -ox * s + oy * c, eye.z())
        v = (dx * c + dy * s, -dx * s + dy * c, d.z())
        t0, t1 = 0.0, best
        for p, q, lo, hi in zip(o, v, (-fw / 2, -fd / 2, 0.0), (fw / 2, fd / 2, top)):
            if abs(q) < 1e-9:
                if not lo <= p <= hi:
                    t1 = -1.0
                continue
            a0, a1 = sorted(((lo - p) / q, (hi - p) / q))
            t0, t1 = max(t0, a0), min(t1, a1)
        if t0 <= t1 and t0 < best:
            best, found = t0, uid
    return found


# ------------------------------------------------------------------ shapes
def _soft_block() -> array:
    """A cube whose edges can be rounded. Per corner: which corner, direction of the rounding, normal."""
    steps = [(-1, -45), (-1, -22.5), (-1, 0), (1, 0), (1, 22.5), (1, 45)]
    out = array('f')
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for side in (-1, 1):
            def vertex(i, j):
                sign, d = [0.0] * 3, [0.0] * 3
                sign[axis], d[axis] = side, side
                sign[u], d[u] = steps[i][0], math.tan(math.radians(steps[i][1]))
                sign[v], d[v] = steps[j][0], math.tan(math.radians(steps[j][1]))
                n = math.sqrt(sum(c * c for c in d))
                d = [c / n for c in d]
                return sign + d + d
            for i in range(5):
                for j in range(5):
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)):
                        out.extend(vertex(a, b))
    return out


def _post() -> array:
    """An upright shape with round corners: a cylinder when the radius is half the width."""
    ring = [(sx, sy, math.cos(math.radians(q * 90 + k * 11.25)), math.sin(math.radians(q * 90 + k * 11.25)))
            for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))) for k in range(9)]
    out = array('f')
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        for (sx, sy, dx, dy), z in ((a, -1), (b, -1), (b, 1), (a, -1), (b, 1), (a, 1)):
            out.extend((sx, sy, z, dx, dy, 0, dx, dy, 0))
        for z in (-1, 1):
            for sx, sy, dx, dy in (ring[0], a, b):
                out.extend((sx, sy, z, dx, dy, 0, 0, 0, z))
    return out


def _instances(parts: list[Part]) -> array:
    out = array('f')
    for p in parts:
        nx, ny = p.wall or (0.0, 0.0)
        out.extend((p.x, p.y, p.z, p.w / 2, p.d / 2, p.h / 2, *p.color, p.mat, p.r, p.taper, math.radians(p.rot), 0.0,
                    nx, ny, 1.0 if p.wall else 0.0, p.uid))
    return out


class Renderer(QObject):
    """Keeps the graphics card's programs and shapes, and draws scenes into pictures."""

    def __init__(self):
        super().__init__()
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        self.context = QOpenGLContext()
        self.context.setFormat(fmt)
        if not self.context.create():
            raise RuntimeError('OpenGL is not available')
        self.surface = QOffscreenSurface()
        self.surface.setFormat(self.context.format())
        self.surface.create()
        if not self.context.makeCurrent(self.surface):
            raise RuntimeError('OpenGL could not be started')
        if self.context.format().version() < (3, 3):
            raise RuntimeError('OpenGL 3.3 is needed')
        self.gl, self.more = self.context.functions(), self.context.extraFunctions()
        self.programs = {name: self._program(v, f) for name, v, f in (
            ('parts', VERTEX, FRAGMENT), ('floor', FLOOR_VERTEX, FLOOR_FRAGMENT), ('shadow', VERTEX, SHADOW_FRAGMENT),
            ('blob', BLOB_VERTEX, BLOB_FRAGMENT))}
        self.meshes = {'block': self._mesh(_soft_block()), 'post': self._mesh(_post()), 'quad': self._mesh(array('f', [
            v for x, y in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)) for v in (x, y, 0, 0, 0, 0, 0, 0, 1)]))}
        shadow = QOpenGLFramebufferObjectFormat()
        shadow.setAttachment(QOpenGLFramebufferObject.Attachment.CombinedDepthStencil)
        shadow.setInternalTextureFormat(GL_R32F)
        self.shadow = QOpenGLFramebufferObject(QSize(SHADOW_SIZE, SHADOW_SIZE), shadow)
        self.target: QOpenGLFramebufferObject | None = None
        self.batches: list[tuple[str, str, QOpenGLVertexArrayObject, list[QOpenGLBuffer], int]] = []
        self.floor: tuple[QOpenGLVertexArrayObject, QOpenGLBuffer, int] | None = None
        self.scene: Scene3D | None = None
        if self.gl.glGetError() or not self.shadow.isValid():
            raise RuntimeError('OpenGL could not be set up')

    def _program(self, vertex: str, fragment: str) -> QOpenGLShaderProgram:
        p, kind = QOpenGLShaderProgram(self), QOpenGLShader.ShaderTypeBit
        if not (p.addShaderFromSourceCode(kind.Vertex, vertex) and p.addShaderFromSourceCode(kind.Fragment, fragment)
                and p.link()):
            raise RuntimeError(p.log())
        return p

    @staticmethod
    def _buffer(data: array) -> QOpenGLBuffer:
        b = QOpenGLBuffer()
        b.create()
        b.bind()
        raw = data.tobytes()
        b.allocate(raw, len(raw))
        return b

    def _mesh(self, data: array) -> tuple[QOpenGLBuffer, int]:
        return self._buffer(data), len(data) // 9

    def _attributes(self, stride: int, layout: tuple[tuple[int, int, int], ...], divisor: int) -> None:
        for place, size, start in layout:
            self.gl.glEnableVertexAttribArray(place)
            self.gl.glVertexAttribPointer(place, size, GL_FLOAT, 0, stride * 4, VoidPtr(start * 4))
            self.more.glVertexAttribDivisor(place, divisor)

    def _batch(self, mesh: str, kind: str, instances: array) -> None:
        n = len(instances) // 18
        if not n:
            return
        vao = QOpenGLVertexArrayObject()
        vao.create()
        vao.bind()
        self.meshes[mesh][0].bind()
        self._attributes(9, ((0, 3, 0), (1, 3, 3), (2, 3, 6)), 0)
        buffer = self._buffer(instances)
        self._attributes(18, ((3, 3, 0), (4, 3, 3), (5, 4, 6), (6, 4, 10), (7, 4, 14)), 1)
        vao.release()
        self.batches.append((mesh, kind, vao, [buffer], n))

    def load(self, scene: Scene3D) -> None:
        """Sends a scene to the graphics card. Only needed when something in it changed."""
        self.context.makeCurrent(self.surface)
        for _, _, vao, buffers, _ in self.batches:
            vao.destroy()
            for b in buffers:
                b.destroy()
        if self.floor:
            self.floor[0].destroy()
            self.floor[1].destroy()
        self.batches, self.floor, self.scene = [], None, scene
        solid, glass = [p for p in scene.parts if p.mat != GLASS], [p for p in scene.parts if p.mat == GLASS]
        self._batch('quad', 'blob', array('f', [v for x, y, z, w, d, rot, dark in scene.blobs for v in (
            x, y, z, w / 2, d / 2, 20.0, 0, 0, 0, 0, 0, dark, math.radians(rot), 0, 0, 0, 0, -1)]))
        self._batch('block', 'solid', _instances([p for p in solid if not p.post]))
        self._batch('post', 'solid', _instances([p for p in solid if p.post]))
        self._batch('block', 'glass', _instances(glass))
        data = array('f')
        for poly, material in scene.floors:
            for tri in triangles(poly):
                for i in tri:
                    data.extend((poly[i][0], poly[i][1], 0.0, material))
        if data:
            vao = QOpenGLVertexArrayObject()
            vao.create()
            vao.bind()
            buffer = self._buffer(data)
            self._attributes(4, ((0, 3, 0), (1, 1, 3)), 0)
            vao.release()
            self.floor = (vao, buffer, len(data) // 4)

    def _draw(self, kind: str, program: QOpenGLShaderProgram) -> None:
        for mesh, k, vao, _, n in self.batches:
            if k == kind:
                if kind != 'blob':
                    program.setUniformValue1f('uPost', 1.0 if mesh == 'post' else 0.0)
                vao.bind()
                self.more.glDrawArraysInstanced(GL_TRIANGLES, 0, self.meshes[mesh][1], n)
                vao.release()

    def picture(self, camera: Camera, w: int, h: int, open_side: bool = False, selected: int | None = None,
                background: tuple[float, float, float] = (0.106, 0.114, 0.133)) -> QImage:
        """Draws the loaded scene.

        Args:
            camera: Where it is seen from.
            w, h: Size in pixels.
            open_side: Hide the walls that stand between the camera and the room.
            selected: Piece of furniture to colour blue.
            background: Colour around the rooms.

        Returns:
            The picture.
        """
        self.context.makeCurrent(self.surface)
        gl, scene = self.gl, self.scene or Scene3D()
        view, eye = camera.matrices(scene, w, h)
        x0, y0, x1, y1 = scene.bounds
        mid, reach = QVector3D((x0 + x1) / 2, -(y0 + y1) / 2, 0), math.hypot(x1 - x0, y1 - y0) / 2 + 60
        sun = QVector3D(-0.48, -0.42, 1.05).normalized()
        light = QMatrix4x4()
        light.ortho(-reach, reach, -reach, reach, 10, reach * 4 + 1200)
        light.lookAt(mid + sun * (reach * 2 + 600), mid, QVector3D(0, 1, 0))
        opened = 1.0 if open_side and not camera.walking else 0.0

        gl.glEnable(GL_DEPTH_TEST)
        gl.glDisable(GL_BLEND)
        self.shadow.bind()
        gl.glViewport(0, 0, SHADOW_SIZE, SHADOW_SIZE)
        gl.glClearColor(1, 1, 1, 1)
        gl.glClear(GL_CLEAR_ALL)
        p = self.programs['shadow']
        p.bind()
        p.setUniformValue('uView', light)
        p.setUniformValue('uEye', eye)
        p.setUniformValue1f('uOpen', opened)
        self._draw('solid', p)

        if self.target is None or self.target.size() != QSize(w, h):
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setAttachment(QOpenGLFramebufferObject.Attachment.CombinedDepthStencil)
            fmt.setSamples(4)
            fmt.setInternalTextureFormat(GL_RGBA8)
            self.target = QOpenGLFramebufferObject(QSize(w, h), fmt)
        self.target.bind()
        gl.glViewport(0, 0, w, h)
        r, g, b = (0.80, 0.87, 0.93) if camera.walking else background
        gl.glClearColor(r, g, b, 1)
        gl.glClear(GL_CLEAR_ALL)
        gl.glActiveTexture(GL_TEXTURE0)
        gl.glBindTexture(GL_TEXTURE_2D, self.shadow.texture())

        def begin(name: str) -> QOpenGLShaderProgram:
            q = self.programs[name]
            q.bind()
            q.setUniformValue('uView', view)
            if name != 'blob':
                q.setUniformValue('uEye', eye)
                q.setUniformValue('uSun', sun)
                q.setUniformValue('uSunView', light)
                q.setUniformValue1i('uShadow', 0)
                q.setUniformValue1f('uSoft', 5.0 / reach)
            return q
        if self.floor:
            begin('floor')
            self.floor[0].bind()
            gl.glDrawArrays(GL_TRIANGLES, 0, self.floor[2])
            self.floor[0].release()
        gl.glEnable(GL_BLEND)
        gl.glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE_MINUS_SRC_ALPHA)
        gl.glDepthMask(0)
        self._draw('blob', begin('blob'))
        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)
        p = begin('parts')
        p.setUniformValue1f('uOpen', opened)
        p.setUniformValue1f('uSelected', float(selected or 0))
        p.setUniformValue1f('uGlass', 0.0)
        self._draw('solid', p)
        gl.glEnable(GL_BLEND)
        gl.glDepthMask(0)
        p.setUniformValue1f('uGlass', 1.0)
        self._draw('glass', p)
        gl.glDepthMask(1)
        gl.glDisable(GL_BLEND)
        self.target.release()
        return self.target.toImage().convertToFormat(QImage.Format.Format_RGB32)


_renderer: Renderer | None = None
_problem = ''


def renderer() -> Renderer | None:
    """The one renderer of the program, or ``None`` if this computer cannot use it."""
    global _renderer, _problem
    if _renderer is None and not _problem:
        if QGuiApplication.platformName() in ('offscreen', 'minimal'):
            _problem = 'no graphics on this platform'
            return None
        try:
            _renderer = Renderer()
            QGuiApplication.instance().aboutToQuit.connect(_close)
        except Exception as ex:  # noqa: BLE001 - any graphics problem means: use the simple drawing
            _problem = str(ex) or type(ex).__name__
    return _renderer


def _close() -> None:
    """Lets go of the graphics card before Qt closes."""
    global _renderer, _problem
    if _renderer is not None:
        _renderer.context.makeCurrent(_renderer.surface)
        _renderer.target = _renderer.shadow = None
        _renderer.batches, _renderer.floor = [], None
        _renderer, _problem = None, 'closed'


def available() -> bool:
    """Whether the nicer view can be used here."""
    return renderer() is not None
