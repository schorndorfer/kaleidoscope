# Girih subdivision (pl-1gd): Lu & Steinhardt's Darb-i Imam rules

Lu & Steinhardt, "Decagonal and Quasi-Crystalline Tilings in Medieval Islamic Architecture",
*Science* 315 (2007) 1106–1110, Fig. 3D–E, draw how the Darb-i Imam shrine (Isfahan, 1453)
subdivides a large girih **bowtie** (D) and **decagon** (E) into small girih tiles (decagons,
elongated hexagons, bowties); the same rules fit the shrine's portal and a portal of the
Friday Mosque of Isfahan (SOM Fig. S7). The text gives no hexagon rule, so the pattern
subdivides once, from large decagons and bowties.

What's here, and how the rules were read (no transcription by eye):

1. `pdf_polygons.py` reads the filled polygons, with their fill colours, out of the paper's
   page 4 content stream (the figure is vector art): green hexagons, pink bowties and pale
   blue decagons.
2. `digitize.py` takes panels D and E: the large tile is the union of its pieces (the figure
   clips them to it); its edge is 34.03 page units in both, the small tiles' 4.018, a ratio
   of 8.469, which is **2φ³ = 8.472** to the drawing's precision. Each piece is fitted with a
   whole girih tile (the core's templates, turned in 36° steps from the large tile's edges;
   within 0.005 of a small edge), every vertex is then solved for at once with every small
   edge exactly 1/(2φ³) along one of the ten directions (vertices moved at most 0.017 of an
   edge), and the rule is centred exactly by its symmetry (both rules are fully symmetric:
   the decagon's under all ten turns and mirrors, the bowtie's under its four).
   Result (kept in the core as `src/persian_light/persia/data/girih_subdivision.json`): the decagon as 211 whole small tiles, the bowtie as 43, in the frame
   of the core's large tile (`girih.tile_template`, unit edge), the ones along the edge
   reaching past it, as in the figure.
3. `check.py` subdivides patches of large decagons and bowties grown by the core: each small
   tile straddling two large tiles comes out the same from both (to 10⁻⁹), none overlap, and
   they cover the patch.
4. `preview.py` draws the rules and a subdivided patch as girih glass, the large tiles'
   straps over it.

    uv run python -I prototypes/girih_subdivision/pdf_polygons.py <paper.pdf> 255718 polys.json
    uv run python -I prototypes/girih_subdivision/digitize.py polys.json rules.json
    uv run python -I prototypes/girih_subdivision/check.py rules.json patch.png

The paper's PDF isn't kept here (the authors' copy is at peterlu.org); `255718` is the byte
offset of page 4's content stream in the copy read on 7 Dec 2026.
