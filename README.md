# replicate

Run **any** model on [Replicate](https://replicate.com) from any agent, with zero dependencies.

`rep` is a single stdlib-only Python CLI. Ask it for a model's live schema, then run it —
it adapts its arguments to whatever the model needs, auto-uploads local files, waits for
the prediction, and drops the downloaded outputs on disk.

No per-model wrappers. No SDK, no venv, no `pip install`. Python 3 ≥ 3.6.

## Why

Every Replicate model has its own input schema. Hardcoding wrappers per model rots fast.
Replicate's API is uniform, and each model publishes its schema — so a thin client plus a
**learned quirks file** covers every model: the CLI fetches schemas live; the quirks
file (`references/models.md`) accumulates what the API *can't* tell you — surprising
enums, locked output formats, cost traps, prompt tips. Append a bullet per lesson and the
skill gets smarter with every model you use.

This ships as an [agent skill](SKILL.md) — drop it into Claude/Hermes/OpenViking/Cursor/skills
libraries or just hand the file to your agent. It's framework-agnostic.

## Quick start

```bash
# token (r8_...): env var REPLICATE_API_TOKEN, or:
echo "r8_yourtoken" > ~/.config/replicate/token && chmod 600 ~/.config/replicate/token

# what does this model need?
rep schema recraft-ai/recraft-crisp-upscale

# run it — local file paths auto-become data URIs
rep run recraft-ai/recraft-crisp-upscale image=~/photo.jpg
# → ~/Desktop/replicate-out/recraft-crisp-upscale_<ts>/out_0.webp
```

## Commands

| command | does |
|---|---|
| `rep schema <owner/name> [--json]` | live input schema: types, defaults, required, enums |
| `rep run <owner/name> key=value ...` | run a prediction, wait, download outputs |
| `--json` | machine-readable result (paths + prediction id) |
| `--no-wait` | fire and forget |

Value parsing accepts JSON types (`5`, `2.5`, `true`, `["a","b"]`); bare text stays a
string. Local file paths are auto-detected and inline-encoded for `uri`-typed inputs.

Installed PATH binary: symlink `scripts/rep.py` somewhere on `$PATH`, e.g.

```bash
ln -sf "$PWD/scripts/rep.py" ~/.local/bin/rep
```

Schemas are cached at `~/.cache/replicate-skill/schemas.json` for 7 days; delete the file
to re-fetch after a model ships a new version.

## Use as an agent skill

- **OpenViking**: `ov skills add <path-to-this-repo>`
- **Claude / Hermes / any skills dir**: copy or symlink this folder into your skills
  directory; `SKILL.md` carries the frontmatter.

Agents should read `SKILL.md`, run `rep schema <model>`, check
`references/models.md` for known quirks, run, and **append new quirks** they discover.

## Quirks registry

`references/models.md` is the part that improves over time. Format: one section per
model, bullets for facts the schema doesn't express. Current seeds:

- `recraft-ai/recraft-crisp-upscale` — single input, fixed 4×, webp-only, timings
- `black-forest-labs/flux-dev` — `megapixels` enum trap, explicit `aspect_ratio`
- general — Cloudflare rejects `Python-urllib` UA (error 1010), paginate-with-caution

## Cost discipline

Every run bills. Default to 1 output, smallest accepted size, and don't retry blindly.
`rep schema --json` shows the model's rate limits and hardware before you batch.

## License

[MIT](LICENSE)
