# Reference log

What each part of the world is drawn from, how sure we are, and where we departed from the source. It exists for cultural care (see the plan's risks): so that what we present as Persian can be traced, checked, and corrected, and so an expert reviewer (pl-pqa) can see at a glance what rests on a source, what on general knowledge, and what is ours.

**Confidence**, for each claim we build on:
- **Sourced**: read in a source listed here.
- **General**: widely stated, but not yet checked against a source we list. Check before the game is actively promoted.
- **Ours**: our design or estimate, not a historical claim.

Reference photos are for study only and are never shipped (see the plan's licensing risk). Add an entry whenever a space, pattern or sound draws on a new precedent, and record departures as we make them.

## Buildings and spaces

### Glass Hall: the winter prayer hall of Nasir al-Mulk, Shiraz (Qajar, 1876–88)
- **Sourced**: the western (winter) shabestan has stained glass in seven wooden orosi doors in its east wall facing the court, so it is lit in the morning; two rows of six spiral-carved columns divide it; it is roofed with arches and vaults, with no dome.
- Sources consulted on 2026-11-27, named in the task notes without URLs: Wikipedia (Nasir al-Molk Mosque), itto.org, tappersia, orienttrips, KÜRE. Re-find them and record the links.
- **Ours**: the dimensions (28 × 13 m, 7 × 3 bays of about 4 m; no source we found gives them), the arch family and vault surface (`core/bays.py`), the muqarnas niche in the west wall where a mihrab would be, the tile designs on the vaults, the carpet layout.
- Departures: the glass is generated (Hankin and girih patterns), not copied from the building's panels; the niche's hood is our generated muqarnas.

### Courtyard: after Nasir al-Mulk's court
- **General**: a rectangular court with a long pool on its axis and planted beds; two-storey arcaded façades with tiled frames.
- **Ours**: the size (25.2 × 36 m, a whole number of 3.6 m bays), the chahar bagh layout of four beds on a cross path, the façade texture, the planting.

### Vestibule (dehliz)
- **General**: Persian houses and mosques are entered through a small, dim vestibule rather than straight from the street into the court, often with a turn (compression, then release).
- **Ours**: ours is straight and on the court's axis, so the first view is down the pool. A bent entrance would be closer to type (see pl-z4b for the hammam's).

### Dome chamber
- **General**: a square room carried to a dome on pendentives over a windowed drum is a common Persian type.
- **Ours**: this room is not from Nasir al-Mulk or any one building. Its size, its sixteen drum windows and its glass are ours. Precedents to study: Sheikh Lotfollah (Isfahan) for a dome chamber whose light moves round the walls.

### Muqarnas iwan
- **General**: the iwan (a vaulted hall open at one end) framed by a pishtaq is the standard Persian façade element; a muqarnas hood at its back is common.
- **Sourced** (the hood's cells): see muqarnas under geometry below.
- **Ours**: its place on the court's east wall (Nasir al-Mulk's court has iwans, but we haven't checked their placement or form), its proportions, its tiles. Not yet: the alfiz and inscription band a real pishtaq would carry.

### Hammam: after the hot room of the Vakil bath, Shiraz (Zand, c. 1760s–70s, Karim Khan)
- **Sourced** (Encyclopaedia Iranica, so far from a search summary: read the entry in full before quoting): the square hot room (garm-khana) is roofed by a canopy of vaults resting on four columns, and lit by domed glass openings set into the peaks of the vaults. The building is masonry, brick and sarooj mortar.
- **General** (popular guides, Wikipedia): twisted ("candy-twist") stone columns; an octagonal changing hall (sarbineh) with eight columns under a dome; sources disagree on the date.
- **General** (Iranian baths): built down into the ground, entered by a stair; roofs of domes glazed with convex glass that lets light in and keeps eyes out (Sultan Amir Ahmad bath, Kashan). A daylighting study of a Bursa hammam (Ottoman, not Persian) reports oculi of 18–25 cm capped with glass bells, together rarely more than 2 % of the floor area.
- **Ours**:
  - The 3 × 3 bays of 3.6 m and the 3 m depth are estimates.
  - The oculi are eight-pointed stars of flat glass, 0.64 m across, one per crown. Real openings are smaller, more numerous and capped with glass bells. Their total area (1.85 % of the floor) matches the study's 2 %, but from fewer, bigger openings: deliberate, so each makes a legible star of light.
  - The qanat channel and central pool are our invention. We found no source that a qanat fed this bath; Iranian baths drew water to a reservoir that was heated from below.
  - Whitewashed plaster vaults, and a straight stair from a mosque-complex vestibule: a real bath was a separate building with a bent entrance and a cold hall first (pl-z4b).
- **Ours** (pl-z4b): the cold hall (sarbineh) and bent passage follow the general type (a cold hall before the hot one, a bent way between them to keep the heat in and the view out), not the Vakil bath's plan: square and domed on pendentives (real ones often octagonal, on squinches), a central pool, a glazed eye 1.8 m across at the crown, the passage turning twice.
- Sources: [Encyclopaedia Iranica, "Ḥammām-e Wakil"](https://www.iranicaonline.org/articles/ammam-e-wakil); [Wikipedia, Vakil Bathhouse](https://en.wikipedia.org/wiki/Vakil_Bathhouse); [visitiran.ir, Vakil historic bath](https://www.visitiran.ir/index.php/attraction/vakil-historic-bath); [Lonely Planet, Hammam-e Vakil](https://www.lonelyplanet.com/points-of-interest/hammam-e-vakil/451419); [Encyclopaedia Iranica, "Bathhouses i. General"](https://www.iranicaonline.org/articles/bathhouses/bathhouses-i-general/). The Bursa figures and the Kashan glass came from search summaries of a [daylighting study](https://dergipark.org.tr/en/download/article-file/2613352) and a [Kashan bathhouse page](https://www.360cities.net/image/sultan-amir-ahmad-hammam-bathhouse-kashan-iran); neither read in full yet, so check the attribution before quoting.

### Columns: Shiraz spiral columns
- **General**: spiral-fluted monolithic columns are characteristic of Zand and Qajar Shiraz (the Vakil Mosque's prayer hall, Nasir al-Mulk's winter hall).
- **Ours**: the profile (six flutes, 0.35 turns per metre, the plinth, the capital, the rose abacus in the hall).

### Carpets
- **General**: the lachak-toranj ("corners and medallion") layout of Kashan, Isfahan and Tabriz carpets.
- **Ours**: the designs and palettes; the eight-fold star in the medallion is the glass's geometry, not a carpet motif we've sourced.
- **General** (the motifs the carpets are being rebuilt from, `persia/motifs.py`, pl-73x): the scrolling *islimi* vine with leaves and buds; the *shah abbasi* palmette (a fan-shaped bloom in layers, here three nested scalloped fans with a crown and calyx leaves); the rosette; the *islimi* split-leaf arabesque. Common across Safavid and later carpets of Isfahan, Kashan and Tabriz; our drawings are simplified geometric constructions of the general forms, not copies of any carpet. To check in the expert review (pl-pqa), with the names.

## Geometry

- **Hankin's polygons-in-contact method** for star patterns: rays from each tile edge's midpoint at a contact angle, meeting inside the tile. Studied through Craig Kaplan's accounts (Kaplan, "Islamic star patterns from polygons in contact", Graphics Interface 2005); Hankin's own papers (*Memoirs of the Archaeological Survey of India*, 1925) are still to read. **General** until then.
- **Girih tiles** (decagon, pentagon, hexagon, bowtie, rhombus) and their strapwork: Lu & Steinhardt, "Decagonal and quasi-crystalline tilings in medieval Islamic architecture", *Science* 315 (2007). Our patches grow by search; their subdivision rules for the Darb-i Imam shrine (Isfahan, 1453), Fig. 3D–E, are read exactly from the figure's vector paths (`persia/girih_subdivision.py`, `prototypes/girih_subdivision/`, pl-1gd): a large decagon and bowtie each filled with small girih tiles, the small edge 1/(2φ³) of the large; the same rules fit the shrine's portal and the Friday Mosque of Isfahan (their fig. S7). Supporting material: Figs. S1–S8, at the authors' site (peterlu.org). Raymond Tennant, "Medieval Islamic Architecture, Quasicrystals, and Penrose and Girih Tiles" (*Bridges* 2008, 297–304), gives the rule's tile counts as a matrix, with a large hexagon's too (22 bowties, 22 hexagons, 10 decagons); ours match it for the bowtie and decagon. The sentence above the matrix swaps hexagons and decagons. Peter Cromwell, "The Search for Quasi-Periodicity in Islamic 5-fold Ornament" (*Mathematical Intelligencer* 31, 2009, 36–56), accepts the subdivision but not the quasi-periodic reading: the Isfahan designs fit one common repeating field of decagons and bowties, divided once, and no large hexagon is known from them.
- **Muqarnas**: **Sourced** from al-Kāshī's 15th-century account as analysed by Yvonne Dold-Samplonius and Silvia Harmsen ("The muqarnas plate found at Takht-i Sulayman", *Muqarnas* 22, 2005; Harmsen's thesis): the plan vocabulary of squares, rhombi, half-squares, half-rhombi, almonds, jugs and bipeds, each cell vertical facets under a roof. **Ours**: concentric rings rather than al-Kāshī's grids, so our cells are radial versions of his (true 45° grid plans: pl-psu.17).
- **Haft-rangi tiles**: **General** (the seven-colour glazed tiles of Safavid and Qajar work). Our tile textures are Hankin patterns in role-based palettes; the palettes named Shiraz, Isfahan and Kashan are ours, not documented city palettes.
- To read: Jay Bonner, *Islamic Geometric Patterns* (2017); Eric Broug's construction books; Kaplan's ray-length rules for irregular tiles (pl-ase); the Topkapı scroll.

## Light and sky
- Sun position from the standard low-precision declination and hour-angle formulas, at Shiraz's latitude (29.6° N). Not a cultural claim.

## Acoustics, music and poetry (to collect)
- Acoustics: the Ali Qapu music room (its vase-shaped niches, traditionally said to tame echo; **General**, check); the echo under the main dome of the Shah (Imam) Mosque, Isfahan. Our reverb is computed from each layout (Sabine and Eyring), not measured from these buildings.
- Music: the dastgāh system and the radif; instruments (tar, setar, santur, kamancheh, ney, daf).
- **Used** (a synthesized soundtrack for the tour video, `prototypes/music/nava.py`): dastgāh **Navā**, taken as Shur's notes with its tonic on Shur's fourth degree; on G: G, A, B♭, C, D, E-koron (about 850 cents), F, with intervals of 0, 204, 294, 498, 702, 853 and 996 cents. **Ours, not sourced**: the author's understanding, to check in the expert review (pl-pqa), with the santur's tremolo (riz) and the āvāz-like and chahārmezrāb-like phrasing, which are imitations, not transcriptions. The piece itself is original.
- **Used** (the web viewer's test phrase, `web/src/sound.ts`): "in the manner of dastgāh Shur", on G: G, A-koron (taken as a quarter tone flat, 150 cents), B♭, C, and back. **Ours**: note it disagrees with Navā above, which takes that degree at 204 cents; to check in the expert review.
- **Used** (the dastgāh modes as data and the synthesized instruments, `persia/dastgah.py`, `core/music.py`, pl-tv7.7): Shur, Homāyun, Chahārgāh, Māhur and Navā as basic scales in Vaziri's quarter-tone notation (koron and sori taken as 50 cents, a parameter); the tar, setār and santur as synthesized voices (Karplus–Strong plucks tuned exactly by an all-pass in the loop; additive struck strings). **Ours, not sourced**: the author's understanding of each mode's commonly taught scale and of the instruments' character, to check in the expert review (pl-pqa). Background, not consulted for the values: Hormoz Farhat, *The Dastgāh Concept in Persian Music* (Cambridge University Press, 1990), on neutral intervals varying in practice; Vaziri introduced the koron and sori signs.
- **Used** (the one-minute film's soundtrack, `prototypes/music/shur.py`): an original piece in Shur on the core's synthesized setār and santur, its phrases imitating the forms named (darāmad, a chahārmezrāb-like passage, forud), not transcriptions, each shot heard in its room's computed reverb. **Ours**: the scale as above, to check in the expert review.
- **Used** (ambient sound, `core/ambience.py`): a fountain's splash at the court pool. **General**/**Ours**: we haven't checked that Nasir al-Mulk's pool has jets.
- **Planned** (the Book, pl-eg7): a *Divan* of Hafez in *nastaʿlīq*, two columns with *jadval* rules and a *sarlowh*, consulted at random after the *fāl-e Hafez*. **General**: the custom, the script and the manuscript conventions; to check in the expert review (questions in `docs/expert-review.md`). Not the Qurʾan as a game object, and a plain lectern rather than a *rahl*.
- Poetry: Hafez and Saadi (both buried in Shiraz), Rumi; Persian quantitative meter (ʿarūż). The Persian texts are public domain; translations must be public domain or our own.
- **Used** (the Book's text, `persia/texts/divan.json`, pl-eg7.2): Hafez, ghazals 1 and 3, **Sourced**: copied (not retyped) by the project owner from [Ganjoor, ghazal 1](https://ganjoor.net/hafez/ghazal/sh1) and [ghazal 3](https://ganjoor.net/hafez/ghazal/sh3), whose text follows the Qazvini–Ghani edition (paper source: *Divan of Hafez*, ed. Mohammad Qazvini and Qasem Ghani, calligraphy by Hasan Zarrin-khatt, Zavvār, Tehran, 1320 SH / 1941). Ghazal 1's last half-line is Arabic; some printings read *ghāfel* for *ghāyeb* in it. English: Gertrude Lowthian Bell, *Poems from the Divan of Hafiz* (London: Heinemann, 1897; public domain), her poems I (ghazal 1) and V (ghazal 3), **Sourced**: extracted by script, not retyped, from [Project Gutenberg eBook #74883](https://www.gutenberg.org/ebooks/74883) (HTML, released 12 Dec 2024, proofread by the Online Distributed Proofreading Team from Internet Archive scans), on 6 Dec 2026. Bell's verse is loose, in rhymed stanzas, not couplet for couplet (7 couplets become 28 lines, 9 become 32), so the Book can't set it line against line; her numbering is her own selection's (pl-eg7.5). Ghazal 490, found in the world by the first resonance (pl-0z9.4), **Sourced**: extracted by script, not retyped, from Ganjoor's API for [ghazal 490](https://ganjoor.net/hafez/ghazal/sh490) on 11 Dec 2026, with Bell's poem XXIV extracted from the same Gutenberg HTML; it has no radif and rhymes on *-āyi*. Font: Noto Nastaliq Urdu 4.000 (SIL OFL), `godot/fonts/`; whether its Urdu-style letterforms suit Persian is a reviewer question.
- **Used** (the branching prototype's meter ending, `prototypes/branching/`): Hafez, *Divan*, ghazal 1 (Qazvini–Ghani), first hemistich *Alā yā ayyuha s-sāqī, adir ka'san wa nāwilhā* (in Arabic, as the ghazal opens). Its meter is given as *hazaj-e mosamman-e sālem*, *mafāʿīlon* four times, each foot short–long–long–long; the path follows that template (16 syllables), not a syllable-by-syllable scansion of our own, so overlong syllables don't arise. **Sourced** (the meter: Ganjoor's page for ghazal 1 gives *mafāʿīlon* ×4, *hazaj-e mosamman-e sālem*); the transliteration is ours, to check in the expert review (pl-pqa). The gloss shown with it is ours.

## Still to study
Sheikh Lotfollah and Darb-i Imam (Isfahan); Kashan merchant houses; Yazd windcatchers; Fin Garden (Kashan) for water in channels; the Vakil Mosque (Shiraz) for its columns.

## Review
The questions for the reviewer are gathered in `docs/expert-review.md`. Before the game is actively promoted, someone with expertise in Persian architecture (and in Persian music, once there is music) should review this log and the world against it (pl-pqa).
