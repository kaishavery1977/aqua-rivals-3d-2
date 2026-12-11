    def _settle_letter(self, letter, i, alpha=1.0, lift=0.0):
        """A letter at rest: placed, breathing, both layers in step.

        ``lift`` raises the wordmark as a block (the loading hand-off and the
        wipe both use it) and ``alpha`` fades it, so a phase change reads as a
        camera move instead of a cut.  The outline is driven from the same
        numbers: a stroke that stayed behind while the fill moved would show
        as a cyan ghost.
        """
        node = letter["node"]
        bob = 2.5 * math.sin(self.t * 1.7 + i * 0.55)
        orbit_depth = 0.8 * math.cos(self.t * 2.0 + i * 0.7)
        y = px(self.WORD_Y + bob + orbit_depth + lift)
        # A slow, very small warm/cool shimmer keeps the glyphs alive.
        sparkle = 0.5 * math.sin(self.t * 5.0 + i * 1.3)
        warm = 0.06 * sparkle * math.sin(self.t * 3.0)
        node.setPos(px(letter["x"]), y)
        node.setFg((1.0 + warm, 1.0, 1.0 - warm * 0.5, alpha))
        node.setScale(px(self.WORD_SIZE) * (1.0 + sparkle * 0.01))
        outline = letter.get("outline")
        if outline is not None:
            outline.setPos(px(letter["x"]), y)
            outline.setScale(px(self.WORD_SIZE) * self.OUTLINE_GROW
                             * (1.0 + sparkle * 0.01))
            outline.setFg(self.OUTLINE_COLOR + (alpha * self.OUTLINE_ALPHA,))

