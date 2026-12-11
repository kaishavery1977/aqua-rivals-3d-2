"""One screen-space pass over the 3D view, mobile only.

The game has no shader pipeline: every surface is vertex-coloured geometry with
its lighting baked in, so there is nowhere to add bloom or a colour grade at the
object level.  This module renders the whole 3D scene into a texture buffer and
draws it back through a single fragment shader that does four jobs in one pass:

* FXAA-lite edge softening, because MSAA is measured at roughly double the
  frame cost on this class of GPU and no quality tier enables it;
* cheap bloom, gathered from the same four taps the edge test already needs, so
  the effect stays at five texture fetches per pixel;
* a teal grade and a vignette, which is what makes the baked art read as a
  graded image rather than flat colour;
* nothing else - the HUD is 2D and stays outside the pass.

Re-routing works by mirroring the game's own display regions onto the buffer:
the window keeps its display region objects (the game reads and writes their
dimensions in split screen), but they are deactivated while the mirror renders
the same camera into the buffer.  The quad sits in the 2D pass at a very low
sort key, so it lands over the scene and under every HUD element.
"""

import sys

from panda3d.core import (
    CardMaker,
    FrameBufferProperties,
    SamplerState,
    Shader,
    Texture,
    Vec2,
    Vec3,
)

# Per-tier strengths.  "mode" 1 skips the bloom taps entirely (a uniform branch,
# so a coherent branch skips the fetches as well): LOW pays for the grade and
# the edge test only.
_TIERS = {
    "low":    dict(mode=1.0, aa=0.55, bloom=0.00, sharpen=0.30,
                   grade=(0.97, 1.00, 1.04), lift=(0.000, 0.006, 0.014), vig=0.24),
    "medium": dict(mode=2.0, aa=0.70, bloom=0.22, sharpen=0.45,
                   grade=(0.96, 1.01, 1.05), lift=(0.000, 0.008, 0.020), vig=0.30),
    "high":   dict(mode=2.0, aa=0.85, bloom=0.32, sharpen=0.60,
                   grade=(0.95, 1.02, 1.06), lift=(0.000, 0.010, 0.024), vig=0.34),
    "ultra":  dict(mode=2.0, aa=1.00, bloom=0.40, sharpen=0.70,
                   grade=(0.94, 1.02, 1.07), lift=(0.000, 0.012, 0.028), vig=0.36),
}

_VERTEX = """{header}
attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
uniform mat4 p3d_ModelViewProjectionMatrix;
varying vec2 v_uv;
void main() {{
  v_uv = p3d_MultiTexCoord0;
  gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}}
"""

_FRAGMENT = """{header}
varying vec2 v_uv;
uniform sampler2D p3d_Texture0;
uniform vec2 u_texel;
uniform float u_mode;
uniform float u_aa;
uniform float u_bloom;
uniform float u_sharpen;
uniform vec3 u_grade;
uniform vec3 u_lift;
uniform float u_vignette;

const vec3 L = vec3(0.299, 0.587, 0.114);

void main() {{
  vec3 c = texture2D(p3d_Texture0, v_uv).rgb;
  if (u_mode > 0.5) {{
    // four diagonal taps, two texels out: wide enough to sway an edge, tight
    // enough to double as the bloom gather
    vec2 d = u_texel * 2.0;
    vec3 a = texture2D(p3d_Texture0, v_uv + vec2( d.x,  d.y)).rgb;
    vec3 b = texture2D(p3d_Texture0, v_uv + vec2(-d.x,  d.y)).rgb;
    vec3 e = texture2D(p3d_Texture0, v_uv + vec2( d.x, -d.y)).rgb;
    vec3 f = texture2D(p3d_Texture0, v_uv + vec2(-d.x, -d.y)).rgb;

    float lc = dot(c, L);
    float lo = min(min(dot(a, L), dot(b, L)), min(dot(e, L), dot(f, L)));
    float hi = max(max(dot(a, L), dot(b, L)), max(dot(e, L), dot(f, L)));
    // only soften where the neighbourhood actually disagrees, so flat water
    // and menu panel edges stay crisp
    float edge = smoothstep(0.02, 0.22, hi - lo);
    vec3 blur = (a + b + e + f) * 0.25;
    // Half weight on the blend: a full FXAA mix turned every fish silhouette
    // into a grey ramp, which read as a blurry, soft-edged tank.
    c = mix(c, (c + blur) * 0.5, clamp(u_aa * edge * 0.55, 0.0, 1.0));
    // Unsharp mask from the four taps already fetched, so the outline the
    // blend, the bloom and the mip chain all eat away comes back at no cost.
    c = clamp(c + (c - blur) * u_sharpen, 0.0, 1.0);

    if (u_mode > 1.5) {{
      vec3 glow = vec3(0.0);
      float weight = 0.0;
      // Only the brightest highlights bloom now: a low threshold veiled the
      // whole scene and was half of what made the fish look out of focus.
      float la = max(dot(a, L) - 0.70, 0.0); glow += a * la; weight += la;
      float lb = max(dot(b, L) - 0.70, 0.0); glow += b * lb; weight += lb;
      float le = max(dot(e, L) - 0.70, 0.0); glow += e * le; weight += le;
      float lf = max(dot(f, L) - 0.70, 0.0); glow += f * lf; weight += lf;
      if (weight > 0.001) {{
        c += (glow / weight) * min(weight, 1.0) * u_bloom;
      }}
    }}
    c = c * u_grade + u_lift;
    vec2 q = v_uv - vec2(0.5, 0.5);
    float vig = smoothstep(0.85, 0.25, length(q) * 1.35);
    c *= mix(1.0, vig, u_vignette);
  }}
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}}
"""


def _header(es):
    """GLSL preamble for the shader stage in use.

    Panda3D hands GLSL straight to the driver on GLES, which only accepts
    ``#version 100`` with explicit precision; desktop GL 2.1 rejects that and
    wants ``#version 120``.  The body is shared because both dialects accept
    attribute/varying/texture2D.
    """
    if es:
        return "#version 100\nprecision mediump float;"
    return "#version 120"


class PostFX:
    """Renders the 3D scene through the grade/AA/bloom pass."""

    def __init__(self, game):
        self.game = game
        self.buf = None
        self.quad = None
        self.shader = None
        self.pairs = []          # [{"src": window DR, "dst": buffer DR, "was": bool}]
        self.size = (0, 0)
        self.tier = "medium"
        self.es = True
        self.active = False

    # ---------------------------------------------------------------- setup
    def start(self, tier="medium", es=True):
        self.es = es
        self.tier = tier if tier in _TIERS else "medium"
        try:
            self._build()
        except Exception as exc:            # a phone must still boot without it
            print("[AQUA-MOBILE] post-fx off: %r" % (exc,), flush=True)
            self._teardown()
            return False
        self.active = True
        print("[AQUA-MOBILE] post-fx on: tier=%s buffer=%dx%d" % (
            self.tier, self.size[0], self.size[1]), flush=True)
        return True

    def _build(self):
        game = self.game
        win = game.win
        w = max(1, int(win.getXSize()))
        h = max(1, int(win.getYSize()))
        self.size = (w, h)

        # 24-bit depth: the tank relies on depth for the fish and reef layers,
        # and makeTextureBuffer does not ask for depth unless told to.
        fbp = FrameBufferProperties()
        fbp.setColorBits(24)
        fbp.setAlphaBits(8)
        fbp.setDepthBits(24)
        tex = Texture("aqua_post_tex")
        self.buf = win.makeTextureBuffer("aqua_post_buf", w, h, tex, False, fbp)
        self.buf.setSort(-100)      # render the scene before the window draws
        tex.setMinfilter(SamplerState.FTLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        tex.setWrapU(SamplerState.WMClamp)
        tex.setWrapV(SamplerState.WMClamp)

        # The buffer arrives with its own view of the scene; this rig drives it
        # through the game's cameras instead.
        for dr in list(self.buf.getDisplayRegions()):
            dr.setActive(False)

        header = _header(self.es)
        # Shader.make takes the two bodies as strings; Shader.load only accepts
        # filenames in this Panda build, which is why the sources live here.
        self.shader = Shader.make(
            Shader.SL_GLSL,
            _VERTEX.format(header=header),
            _FRAGMENT.format(header=header),
        )

        # Mirror each camera the game drives into the buffer and stand the
        # window copy down.  In split screen both cameras are mirrored; the
        # game keeps toggling the window regions, and tick() follows that.
        for cam_np, src in ((getattr(game, "cam", None), getattr(game, "dr1", None)),
                            (getattr(game, "cam2", None), getattr(game, "dr2", None))):
            if cam_np is None or src is None:
                continue
            dst = self.buf.makeDisplayRegion(*tuple(src.getDimensions()))
            dst.setCamera(cam_np)
            self.pairs.append({"src": src, "dst": dst, "was": bool(src.isActive())})
            src.setActive(False)

        cm = CardMaker("aqua_post_quad")
        # render2d is a fixed square, -1..1 on both axes: aspect2d is the node
        # that applies the window aspect, not render2d.  Framing this quad any
        # wider (a fixed +-2.6, or +-aspect) magnified the buffer sideways by
        # exactly that factor over the full screen, which is what turned every
        # bubble into a wide ellipse and made the whole tank read as stretched.
        # One square quad is a 1:1 copy of the buffer.
        cm.setFrame(-1.0, 1.0, -1.0, 1.0)
        self.quad = game.render2d.attachNewNode(cm.generate())
        self.quad.setTexture(tex)
        self.quad.setShader(self.shader)
        self.quad.setBin("fixed", -2000)    # under every HUD element
        self.quad.setDepthTest(False)
        self.quad.setDepthWrite(False)
        self.quad.setLightOff()
        self.quad.setShaderInput("u_texel", Vec2(1.0 / w, 1.0 / h))
        self.apply_tier(self.tier)

    # ------------------------------------------------------------- uniforms
    def apply_tier(self, tier):
        self.tier = tier if tier in _TIERS else "medium"
        t = _TIERS[self.tier]
        if self.quad is None or self.quad.isEmpty():
            return
        self.quad.setShaderInput("u_mode", float(t["mode"]))
        self.quad.setShaderInput("u_aa", float(t["aa"]))
        self.quad.setShaderInput("u_bloom", float(t["bloom"]))
        self.quad.setShaderInput("u_sharpen", float(t["sharpen"]))
        self.quad.setShaderInput("u_grade", Vec3(*t["grade"]))
        self.quad.setShaderInput("u_lift", Vec3(*t["lift"]))
        self.quad.setShaderInput("u_vignette", float(t["vig"]))

    # ------------------------------------------------------------ per frame
    def tick(self, task):
        if not self.active:
            return task.done
        win = self.game.win
        w, h = int(win.getXSize()), int(win.getYSize())
        if w > 0 and h > 0 and (w, h) != self.size:
            self._rebuild()
            return task.cont
        for pair in self.pairs:
            src, dst = pair["src"], pair["dst"]
            active = bool(src.isActive())
            if bool(dst.isActive()) != active:
                dst.setActive(active)
            if active:
                dims = tuple(src.getDimensions())
                if tuple(dst.getDimensions()) != dims:
                    dst.setDimensions(*dims)
        return task.cont

    def _rebuild(self):
        tier = self.tier
        self._teardown()
        try:
            self._build()
            self.apply_tier(tier)
            print("[AQUA-MOBILE] post-fx rebuilt %dx%d" % self.size, flush=True)
        except Exception as exc:
            print("[AQUA-MOBILE] post-fx rebuild failed: %r" % (exc,), flush=True)
            self._teardown()
            self.active = False

    def _teardown(self):
        pairs = self.pairs
        self.pairs = []
        buf = self.buf
        self.buf = None
        for pair in pairs:
            try:
                if buf is not None:
                    buf.removeDisplayRegion(pair["dst"])
            except Exception:
                pass
            try:
                pair["src"].setActive(pair["was"])
            except Exception:
                pass
        if self.quad is not None:
            try:
                if not self.quad.isEmpty():
                    self.quad.removeNode()
            except Exception:
                pass
        self.quad = None
        if buf is not None:
            try:
                self.game.graphicsEngine.removeWindow(buf)
            except Exception:
                pass
        self.active = False


def install(game, tier="medium", es=True):
    """Build the rig and start its sync task.  Returns the PostFX or None."""
    fx = PostFX(game)
    if not fx.start(tier=tier, es=es):
        return None
    try:
        game.taskMgr.add(fx.tick, "mobile-post-fx")
    except Exception as exc:
        print("[AQUA-MOBILE] post-fx task failed: %r" % (exc,), file=sys.stdout)
        fx._teardown()
        return None
    return fx
