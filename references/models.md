# Replicate model quirks — the API can't tell you these

One section per model. Append what a run taught you. Keep schema-derived facts out —
`rep schema` always has those fresh.

## recraft-ai/recraft-crisp-upscale

- Single required input: `image` (path/URL, auto-coerced). No other knobs.
- **Upscales exactly 4×** and **always outputs `.webp`** — no format/quality/size
  controls. Confirmed: 256→1024 test, and a real 768×1024 WhatsApp photo → 3072×4096.
- Real-photos ~10 s each, ~10 MB webp out. Cheap; batch-friendly.
- Good for crisp line content; acceptable on interior photos, but verify for
  over-smoothing (it "cleans" compression noise, so detail can go slightly plastic).

## black-forest-labs/flux-dev

- `megapixels` accepts ONLY `"1"` or `"0.25"` — other values 422.
- Set `aspect_ratio` explicitly (default `1:1`). 28 steps for photoreal/film-grade.
- 16:9 @ 1MP = 1344×768; for >1MP use flux-pro.
- Output `FileOutput` in SDK — irrelevant via `rep` (files land on disk).

## general

- `client.models.list()` pagination hangs on thousands of models; probe full names instead.
- Tokens are `r8_…`; the Hermes VPS copy is the source (`/home/hermes/.hermes/.env`);
  local copy at `~/.config/replicate/token`.
- Replicate/Cloudflare rejects the default `Python-urllib` UA (error 1010) — `rep`
  already sends `rep-cli/1.0`; keep that header if you hand-roll another client.
