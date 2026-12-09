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
    is wood (bars, transom, mullions, medallion rims); its head is a sunburst of coloured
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
        # Just above the transom, in the sunburst's first ring: coloured glass, opaque.
        g = at(win.center_x + 0.4, win.spring + 0.05)
        assert g[3] == 255 and np.abs(g[:3] - wood).sum() > 60
