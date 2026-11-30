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
