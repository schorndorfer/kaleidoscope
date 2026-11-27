# persian-light

An explorable world of Persian-inspired architecture where light is the main character: sun through stained glass, with geometry generated rather than hand-placed.

The Python package (`src/persian_light`) generates patterns and architecture and exports standard files; the web app (`web/`) renders them. See [`docs/plan.md`](docs/plan.md) for the roadmap and [`docs/decisions.md`](docs/decisions.md) for decisions made so far.

## Quick start

```sh
uv sync                                  # Python 3.12+ environment
uv run pytest                            # tests
uv run persian-light build-assets        # generate assets into web/public/assets/

cd web
npm install                              # Node 22+
npm run dev                              # http://localhost:5173
```

## Prototype

`prototypes/glass-hall/index.html` is the single-file proof of concept (open it directly in a browser). Live version: https://claude.ai/artifact/X1cj4wYwnnowyBJTqBY8pd
