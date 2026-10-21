---
name: replicate
description: Run any model on Replicate from any agent. Zero-dependency `rep` CLI at ~/.local/bin/rep — fetches each model's live schema, adapts arguments on the fly, downloads outputs. Use when the user wants to run inference, generate, upscale, transcribe, or animate via Replicate.
version: 1.0.0
license: MIT
tags: [replicate, inference, image, api, cli]
---

# Replicate skill

Run **any** Replicate model with one CLI. No per-model scripts: `rep` reads each model's
live schema from the API and adapts. Quirks that the API cannot express live in
`references/models.md` (append as you learn them — that is how this skill improves).

## Commands

```bash
rep schema <owner/name> [--json]   # params: types, defaults, required, enums
rep run <owner/name> key=value …   # run + download outputs
```

- Token: `$REPLICATE_API_TOKEN` or `~/.config/replicate/token` (`r8_…`).
- Values take JSON types: `5`, `2.5`, `true`, `["a","b"]`; bare text stays a string.
- **Local file paths are auto-detected** and sent as data URIs — for image/audio/video
  inputs just pass a path or URL, no uploading ceremony.
- Outputs: URLs printed + files saved to `~/Desktop/replicate-out/<model>_<ts>/`.
  Poll-free: `run` waits and prints saved paths; use `--json` for machine output.
- Schema cache: `~/.cache/replicate-skill/schemas.json`, 7-day TTL; delete the file to
  re-fetch (do this when a model ships a new version).

## Workflow for an unknown model

1. `rep schema owner/name` — see what inputs exist, which are required, what defaults
   you can override.
2. Check `references/models.md` for a quirks entry on that model (megapixels enums,
   output-format locks, known timeouts, prompt tips).
3. `rep run owner/name key=value …`. On a 422, re-read the schema line the error names.
4. If you hit something the schema doesn't warn about (surprising enum, locked output
   format, cost trap), **append it to `references/models.md`** — one bullet, one model.

## Costs

Every run bills. Default to 1 output, smallest accepted size, and don't loop
retries blindly. Check `rep schema --json` for rate limits before batching.

## Known quirks (seed — details in references/models.md)

- Output files come back as real files on disk, never as `FileOutput` junk.
- `black-forest-labs/flux-dev`: `megapixels` only accepts `"1"` or `"0.25"` — anything
  else 422s. `aspect_ratio` defaults to `1:1`, so set it explicitly. 28 steps for film-grade.
- Don't paginate `models.list()` to discover models — it times out. Probe by full name.
