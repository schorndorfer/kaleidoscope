# The notebook site

A Quarto blog of notebooks about the project, published with the web viewer to GitHub Pages. Posts live in `posts/<date>-<slug>/index.ipynb` (or `index.qmd`), each with its images beside it.

## Writing a post

1. Make a folder `posts/YYYY-MM-DD-slug/` with an `index.ipynb`. Its first cell is a **raw** cell holding the front matter:
   ```yaml
   ---
   title: "…"
   description: "…"
   date: YYYY-MM-DD
   categories: [geometry, light]
   image: thumbnail.png      # shown in the listing
   draft: true               # until it's ready to publish
   ---
   ```
2. Run it and save its outputs. Quarto never runs notebooks (`execute: enabled: false`), so what's saved is what's published:
   ```sh
   uv run --group site jupyter nbconvert --to notebook --execute --inplace site/posts/<post>/index.ipynb
   ```
   Or run it in Jupyter or VS Code with the project's environment and save.
3. Preview: `quarto preview site` (http://localhost:4200). The **Walk in** links point to `viewer/`, which exists only in the published site; locally, use the dev server (`cd web && npm run dev`) instead.

To embed the world at a moment, put this in a markdown cell. It loads nothing until the reader clicks:
```html
<div class="viewer-embed"
     data-src="../../viewer/?space=nasir-al-mulk&view=glass&t=8&day=172"
     data-poster="still.png"
     data-label="Walk into the Glass Hall at 8:00 on 21 June"></div>
```
`view` is a named view from the layout (`glass`, `pool`, `muqarnas`, `dome`, `hammam`…), `t` the solar hour, `day` the day of the year.

## Publishing

Nothing publishes on push. In GitHub: **Actions → Publish site → Run workflow** (`.github/workflows/pages.yml`). It rebuilds the assets from the core, builds the viewer under `/kaleidoscope/viewer/`, renders the site and deploys it.

One-time setup:
- **Settings → Pages → Source: GitHub Actions.**
- GitHub Pages from a **private** repository needs a paid plan, and the published site is **public** to anyone with the URL either way. Hold posts as `draft: true` until they're ready, and keep `docs/` (especially `docs/worlds/*/sealed/`) out of `site/`.
- **Baked light** (optional): the bakes come from Blender, which CI doesn't run. To publish them, pack them and attach them to a release tagged `bakes`:
  ```sh
  # On a Mac; without your user name or the Mac's own metadata in the archive
  (cd web/public/assets && tar --no-mac-metadata --uid 0 --gid 0 --uname '' --gname '' -czf /tmp/bakes.tar.gz */bakes)
  gh release create bakes /tmp/bakes.tar.gz --title "Baked light" --notes "For the Pages build" \
    || gh release upload bakes /tmp/bakes.tar.gz --clobber
  ```
  Without them, the viewer uses its flat indirect light.

## Before sharing widely

The project's own rule (`docs/decisions.md`, "Audience"): seek an informal look from someone with expertise in Persian art or music before the work travels far. That means before actively promoting it (`docs/decisions.md`, "Public, as Kaleidoscope"); a public site alone doesn't count.
