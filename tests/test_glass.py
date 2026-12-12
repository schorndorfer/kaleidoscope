def test_a_bare_pattern_fills_its_image_with_glass_and_lead():
    """The shadow lamp's shade: the pattern unmasked, coloured glass and dark lead lines."""
    import numpy as np

    from persian_light.persia.glass import GlassDesign, render_pattern
    from persian_light.persia.palettes import LEAD, hex_to_rgb

    img = np.asarray(render_pattern(GlassDesign("4.8.8", 62, "Isfahan"), (256, 128)))
    assert img.shape == (128, 256, 4) and (img[..., 3] == 255).all()  # no mask: all opaque
    lead = np.all(np.abs(img[..., :3].astype(int) - hex_to_rgb(LEAD)) < 12, axis=-1)
    assert 0.05 < lead.mean() < 0.5  # lines, not a sheet
    assert len(np.unique(img[..., :3].reshape(-1, 3), axis=0)) > 20  # coloured glass


def test_the_glass_halls_windows_are_orosi():
    """The hall's glazed windows are set in orosi carpentry (pl-51j.1): in each, a good share
    is wood (bars, transom, mullions, foot panels); its head has rosettes of coloured
    glass, not the pattern; and the open door stays open, its sashes raised out of sight."""
    import numpy as np

    from persian_light.persia.glass import GlassDesign, render_glass
    from persian_light.persia.palettes import WOOD, hex_to_rgb
    from persian_light.persia.windows import GLASS_HALL_PANEL as P

    assert P.frame == "orosi"
    img = np.asarray(render_glass(P, GlassDesign("4.8.8", 62, "Shiraz")), float)
    wood = np.array(hex_to_rgb(WOOD), float)

    def at(x, y):  # wall metres → pixel
        px = P.to_px(np.array([[x, y]]))[0]
        return img[int(px[1]), int(px[0])]

    for i, win in enumerate(P.windows):
        x0, x1 = P.to_px(
            np.array(
                [
                    [win.center_x - win.width / 2, win.bottom],
                    [win.center_x + win.width / 2, win.apex],
                ]
            )
        )[:, 0].astype(int)
        y1, y0 = P.to_px(np.array([[0, win.bottom], [0, win.apex]]))[:, 1].astype(int)
        box = img[y0:y1, x0:x1]
        inside = box[..., 3] > 200
        woody = (np.abs(box[..., :3] - wood).sum(-1) < 40) & inside
        if i in P.doors:
            # Only the frame round the open arch: no bars across it.
            mid = img[(y0 + y1) // 2, (x0 + x1) // 2]
            assert mid[3] == 0
            continue
        share = woody.sum() / inside.sum()
        assert 0.15 < share < 0.5
        # Just above the transom, in the lowest flower: coloured glass, opaque.
        g = at(win.center_x + 0.4, win.spring + 0.05)
        assert g[3] == 255 and np.abs(g[:3] - wood).sum() > 60


def test_orosi_joinery_preserves_four_continuous_panes_for_player_designs():
    import numpy as np

    from persian_light.persia.glass import window_mask_and_frame
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel

    _, fixed, editable = window_mask_and_frame(panel)
    for index, win in enumerate(panel.windows):
        if index in panel.doors:
            continue
        x = win.center_x
        pitch = win.width / 4

        def row(y, x=x, pitch=pitch):
            left, right = panel.to_px(np.array([[x - 2 * pitch, y], [x + 2 * pitch, y]]))
            return int(left[1]), slice(int(left[0]), int(right[0]))

        for frame in (fixed, editable):
            alpha = np.asarray(frame.getchannel("A"))
            panes = alpha[row(1.0)] == 0
            assert np.count_nonzero(np.diff(panes.astype(int)) == 1) == 4
            top, cols = row(2.5)
            bottom, _ = row(1.0)
            assert (alpha[top:bottom, cols][:, panes] == 0).all()
            assert (alpha[row(win.bottom + 0.25)] == 255).all()

        # The two quarter posts stop at the transom in an edited head: a window set at the table
        # fills its whole arch, and the light through it reaches the niche uncut (pl-0z9.4;
        # owner, 12 Dec 2026). Below the transom they carry on.
        def quarters(frame, y):
            line = np.asarray(frame.getchannel("A"))[row(y)]
            return [int(line[round(len(line) * i / 4)]) for i in (1, 2, 3)]

        assert quarters(editable, win.spring + 0.35) == [0, 0, 0]
        assert quarters(fixed, win.spring + 0.35)[::2] == [255, 255]
        assert quarters(editable, win.spring - 0.5)[::2] == [255, 255]


def test_shiraz_arch_has_a_blue_flower_red_crown_and_flanking_stars():
    import numpy as np

    from persian_light.persia.glass import window_mask_and_frame
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel

    _, fixed, edited = window_mask_and_frame(panel)
    win = panel.windows[0]

    def patch(x, y):
        u, v = panel.to_px(np.array([[win.center_x + x, win.spring + y]]))[0].astype(int)
        box = (u - 12, v - 12, u + 12, v + 12)
        assert not edited.crop(box).getchannel("A").getbbox()
        return np.asarray(fixed.crop(box))[:, :, :3].astype(int)

    blue = patch(0.1, 0.56)
    red = patch(0.1, 1.59)
    assert (blue[:, :, 2] > blue[:, :, 0] + 100).mean() > 0.5
    assert (red[:, :, 0] > red[:, :, 2] + 100).mean() > 0.5
    for side in (-1, 1):
        star = patch(side * 0.47, 0.52)
        assert (star.min(axis=2) > 200).mean() > 0.4


def test_original_shiraz_chains_only_replace_the_lower_glazing():
    import numpy as np

    from persian_light.persia.glass import GlassDesign, render_glass
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel

    design = GlassDesign("4.8.8", 62, "Shiraz")
    plain = np.asarray(render_glass(panel, design, supersample=1))
    flowers = np.asarray(render_glass(panel, design, supersample=1, floral_sashes=True))
    changed = np.any(plain != flowers, axis=2)
    for index, win in enumerate(panel.windows):
        if index in panel.doors:
            continue
        for leaf in range(4):
            x = win.center_x + (leaf - 1.5) * win.width / 4
            corners = panel.to_px(np.array([[x - 0.25, 2.70], [x + 0.25, 0.67]]))
            (left, top), (right, bottom) = np.rint(corners).astype(int)
            assert changed[top:bottom, left:right].mean() > 0.8
            changed[top:bottom, left:right] = False
            for y in (1.18, 2.19):
                u, v = np.rint(panel.to_px(np.array([[x, y]]))[0]).astype(int)
                core = flowers[v - 15 : v + 15, u - 15 : u + 15, :3].astype(int)
                red, _, blue = core.mean(axis=(0, 1))
                if leaf in (0, 3):
                    assert blue > red + 50
                else:
                    assert red > blue + 50
    assert not changed.any()  # including the open passage, arch heads and joinery
