    def _build_wordmark(self):
        """The wordmark: an outline layer, a fill layer, and one pivot.

        AQUA is built twice.  The back copy is grown a few percent and tinted
        cyan, so it reads as a stroke around the white fill; the front copy is
        the fill itself.  Each layer gets its own clip plane, which is what
        makes the two-stage reveal possible: the outline is drawn on by a
        vertical front sweeping left to right, then the colour rises into the
        glyphs like water filling a tank.

        ``self._letters`` holds both nodes plus the letter's own left and right
        edges in design pixels, measured once here, so no frame ever has to
        re-measure the font.
        """
        unit = px(1.0) or 1.0
        probes = []
        widths = []
        for ch in "AQUA":
            node = text(self.root, ch, 0, self.WORD_Y, self.WORD_SIZE,
                        C["text"], font="title", shadow=False)
            if node is None:
                continue
            # getWidth() is in font units; the node's own scale turns that
            # into world units, and only then can it become design pixels.
            try:
                w = float(node.textNode.getWidth()) * abs(node.getScale().x) / unit
            except Exception:
                w = self.WORD_SIZE * 0.62
            probes.append(node)
            widths.append(max(w, 1.0))
        if not probes:
            return

        total = sum(widths) + self.TRACKING * (len(widths) - 1)
        self._word_half = total * 0.5

        # One pivot for the whole word so the bounce at the end is a single
        # transform instead of four that have to stay in step.
        self.wordmark = self.root.attachNewNode("wordmark")

        x = -total * 0.5
        base = px(self.WORD_SIZE) * 0.001
        for i, (probe, w) in enumerate(zip(probes, widths)):
            cx = x + w * 0.5
            x += w + self.TRACKING
            # The measuring node was only a ruler: it is replaced by two real
            # layers, the outline first so it draws behind the fill.
            probe.removeNode()
            outline = text(self.wordmark, "AQUA"[i], cx, self.WORD_Y,
                           self.WORD_SIZE, C["text"], font="title",
                           shadow=False)
            fill = text(self.wordmark, "AQUA"[i], cx, self.WORD_Y,
                        self.WORD_SIZE, C["text"], font="title", shadow=False)
            if fill is None:
                continue
            if outline is not None:
                outline.setScale(base * self.OUTLINE_GROW)
                outline.setFg(self.OUTLINE_COLOR + (1.0,))
            fill.setScale(base)
            fill.setFg(C["text"] + (1.0,))
            self._letters.append({
                "node": fill, "outline": outline, "x": cx, "w": w,
                "left": cx - w * 0.5, "right": cx + w * 0.5,
            })
            self._content.append(fill)
            if outline is not None:
                self._content.append(outline)

        if not self._letters:
            return
        # The top of the tallest glyph, so the colour front rises exactly to
        # the top of the word instead of to a guessed number.
        try:
            h = float(self._letters[0]["node"].textNode.getHeight())
            self._word_top = self.WORD_Y + h * base / unit
        except Exception:
            self._word_top = self.WORD_Y + self.WORD_SIZE * 0.82

        self._build_fish()

        self.subtitle = text(self.root, "RIVALS 3D", 0, self.SUB_Y - 26,
                             self.SUB_SIZE, C["accent"], font="title",
                             shadow=False)
        self.subtitle.setFg((0.35, 0.90, 1.0, 0.0))
        self._content.append(self.subtitle)

        self.tagline = text(self.root, "ONE TANK.  TEN LEVELS.  NO MERCY.",
                            0, self.TAG_Y, 15, C["muted"], shadow=False)
        self.tagline.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self.tagline)

        self._build_word_planes()

    # ------------------------------------------------------------ draw-on
    def _build_word_planes(self):
        """Two clip planes, one per layer, in the space they are drawn in.

        Clip planes are evaluated in render space, so a plane parked under
        aspect2d would be scaled by the aspect transform and cut in the wrong
        place.  These live under render2d and are always set from design-pixel
        coordinates through ``_to_render``.
        """
        self._outline_plane = self._make_plane("word_outline_front")
        self._fill_plane = self._make_plane("word_fill_front")
        # Both start fully open: the planes only close in when a stage does.
        self._set_front_x(1e6)
        self._set_front_y(1e6)
        for letter in self._letters:
            if letter["outline"] is not None:
                letter["outline"].setClipPlane(self._outline_plane)
            letter["node"].setClipPlane(self._fill_plane)

    def _make_plane(self, name):
        node = PlaneNode(name)
        node.setPlane(Plane(Vec3(1, 0, 0), Point3(0, 0, 0)))
        return ShowBaseGlobal.render2d.attachNewNode(node)

    def _to_render(self, design_x, design_y):
        """Design pixels to render2d units, the space clip planes live in."""
        try:
            point = ShowBaseGlobal.render2d.getRelativePoint(
                ShowBaseGlobal.aspect2d, Point3(px(design_x), px(design_y), 0))
            return point.x, point.y
        except Exception:
            return px(design_x), px(design_y)

    def _set_front_x(self, x):
        """Keep everything left of design-pixel ``x``."""
        if self._outline_plane is None:
            return
        world, _ = self._to_render(x, 0)
        self._outline_plane.node().setPlane(Plane(Vec3(-1, 0, 0), Point3(world, 0, 0)))

    def _set_front_y(self, y):
        """Keep everything below design-pixel ``y``."""
        if self._fill_plane is None:
            return
        _, world = self._to_render(0, y)
        self._fill_plane.node().setPlane(Plane(Vec3(0, -1, 0), Point3(0, world, 0)))

    def _word_timing(self):
        """When each stage runs, in seconds into the logo phase.

        The sequence has to be over before the phase ends, because the last
        frame of the logo phase is where the title hit sounds: the mark has to
        be standing still when the knock lands, not still moving.
        """
        if self.short:
            return {"outline": (0.04, 0.44), "fill": (0.48, 0.30),
                    "bounce": (0.80, 0.26)}
        return {"outline": (0.16, 0.92), "fill": (1.08, 0.42),
                "bounce": (1.52, 0.46)}

    def _finish_wordmark(self):
        """Open both planes and put the word in its final state.

        Called when the sequence completes and whenever it is cut short - a
        skip at 0.9 s would otherwise leave the glyphs sliced by a plane that
        never finished travelling.
        """
        self._word_done = True
        if self._outline_plane is not None:
            for letter in self._letters:
                if letter["outline"] is not None:
                    letter["outline"].clearClipPlane()
                    letter["outline"].setFg(self.OUTLINE_COLOR + (1.0,))
        if self._fill_plane is not None:
            for letter in self._letters:
                letter["node"].clearClipPlane()
                letter["node"].setFg(C["text"] + (1.0,))

    def _word_step(self, t):
        """Advance the draw-on: outline, then colour, then the bounce."""
        if not self._letters:
            return
        timing = self._word_timing()
        left = min(letter["left"] for letter in self._letters) - 26.0
        right = max(letter["right"] for letter in self._letters) + 26.0

        if not self._word_done:
            start, length = timing["outline"]
            if t < start:
                self._set_front_x(left)
            elif t < start + length:
                # A pen moves at a steady pace; easing it makes the stroke
                # look like it is hesitating.
                k = (t - start) / length
                self._set_front_x(left + (right - left) * k)
            else:
                self._set_front_x(right + 40.0)

            start, length = timing["fill"]
            if t < start:
                self._set_front_y(self.WORD_Y - 40.0)
            elif t < start + length:
                k = (t - start) / length
                low = self.WORD_Y - 8.0
                self._set_front_y(low + (self._word_top + 6.0 - low)
                                  * _ease_in_out(k))
            else:
                self._set_front_y(self._word_top + 40.0)

            if t >= timing["bounce"][0] + timing["bounce"][1]:
                self._finish_wordmark()

        self._word_bounce(t)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i)

    def _word_bounce(self, t):
        """A short damped hop: up, a small overshoot, then still."""
        if self.wordmark is None:
            return
        start, length = self._word_timing()["bounce"]
        u = _clamp((t - start) / length) if length > 0 else 1.0
        if u <= 0.0:
            self.wordmark.setScale(1.0, 1.0, 1.0)
            self.wordmark.setZ(0)
            return
        decay = (1.0 - u) ** 1.4
        scale = 1.0 + 0.085 * math.sin(2.0 * math.pi * 1.7 * u) * decay
        hop = 7.0 * math.sin(math.pi * u) * decay
        self.wordmark.setScale(scale, 1.0, scale)
        self.wordmark.setZ(px(hop))
