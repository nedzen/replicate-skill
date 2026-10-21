#!/usr/bin/env python3
"""rep — run any Replicate model with zero dependencies.

  rep schema <owner/name> [--json]      show live input schema (types, defaults, required)
  rep run <owner/name> key=value ...    run a prediction; local file paths auto-become data URIs
      --json                            machine-readable result
Values accept JSON types (5, 2.5, true, [1,2]); everything else stays a string.
Schemas cached 7 days at ~/.cache/replicate-skill/schemas.json (delete to re-fetch).
Token: $REPLICATE_API_TOKEN or ~/.config/replicate/token (r8_...).
"""

import base64, json, mimetypes, os, sys, time, urllib.request, urllib.error
from pathlib import Path

API = "https://api.replicate.com/v1"
CACHE = Path.home() / ".cache" / "replicate-skill" / "schemas.json"
OUTROOT = Path.home() / "Desktop" / "replicate-out"


def token():
    if os.environ.get("REPLICATE_API_TOKEN", "").strip():
        return os.environ["REPLICATE_API_TOKEN"].strip()
    p = Path.home() / ".config/replicate/token"
    if p.exists():
        t = p.read_text().strip()
        if t:
            return t
    die("no token: set REPLICATE_API_TOKEN or put it in ~/.config/replicate/token")


def req(path, method="GET", body=None, raw=True):
    r = urllib.request.Request(
        API + path,
        data=body if body is None else json.dumps(body).encode(),
        method=method,
        headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json",
                 "User-Agent": "rep-cli/1.0"},
    )
    try:
        with urllib.request.urlopen(r, timeout=60) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:400]
        die(f"HTTP {e.code} on {method} {path}\n{detail}")


def die(msg):
    sys.stderr.write(str(msg) + "\n")
    sys.exit(1)


# ---- schema ----

def model_info(model):
    return req(f"/models/{model}")


def input_schema(info):
    v = info.get("latest_version") or {}
    s = (v.get("openapi_schema") or {}).get("components", {}).get("schemas", {}).get("Input")
    if not s:
        die(f"no Input schema on {info.get('owner', '?')}/{info.get('name', '?')} (model may not have a version)")
    return s


def fetch_schema(model):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text())
        except Exception:
            cache = {}
    hit = cache.get(model)
    now = time.time()
    if hit and now - hit["saved_at"] < 7 * 86400:
        return hit["schema"], hit.get("hardware")
    info = model_info(model)
    if not info.get("latest_version"):
        die(f"{model} has no published version; cannot run")
    schema = {"properties": input_schema(info).get("properties", {}),
              "required": input_schema(info).get("required", []),
              "output": info.get("latest_version", {}).get("openapi_schema", {})
                        .get("components", {}).get("schemas", {}).get("Output"),
              "description": info.get("description", "")}
    cache[model] = {"schema": schema, "saved_at": now,
                    "hardware": info.get("hardware")}
    CACHE.write_text(json.dumps(cache, indent=1))
    return schema, info.get("hardware")


def cmd_schema(model, as_json=False):
    schema, hw = fetch_schema(model)
    if as_json:
        print(json.dumps(schema, indent=1))
        return
    print(f"# {model}\nrequired: {', '.join(schema['required']) or '(none)'}")
    for name, p in schema["properties"].items():
        t = p.get("type") or p.get("allOf", [{}])[0].get("$ref", "?").split("/")[-1]
        bits = [f"type={t}"]
        if "default" in p:
            bits.append(f"default={p['default']!r}")
        if p.get("format") == "uri":
            bits.append("uri (file path or URL ok)")
        if "enum" in p:
            bits.append(f"enum={p['enum']}")
        if "x-constraint" in p:
            bits.append(p["x-constraint"])
        line = f"  {name}: " + " ".join(bits)
        lo, hi = p.get("minimum"), p.get("maximum")
        if lo is not None or hi is not None:
            line += f" [{lo}..{hi}]"
        if "description" in p:
            line += f"  # {p['description'][:100]}"
        print(line)


# ---- run ----

def parse_value(v):
    # JSON-ish values keep their type; bare strings stay strings
    try:
        return json.loads(v)
    except (json.JSONDecodeError, TypeError):
        return v


def coerce(v, param=None, schema=None):
    # local file paths become data URIs for uri-typed params
    if isinstance(v, str) and os.path.isfile(v):
        p = Path(v)
        if param and schema:
            fmt = (schema["properties"].get(param) or {}).get("format")
            ptype = (schema["properties"].get(param) or {}).get("type")
        else:
            fmt, ptype = None, None
        if not param or fmt == "uri" or ptype == "string":
            mt = mimetypes.guess_type(v)[0] or "application/octet-stream"
            return "data:%s;base64,%s" % (mt, base64.b64encode(p.read_bytes()).decode())
    return v


def cmd_run(model, kv, download=None, json_out=False, wait=True):
    schema, hw = fetch_schema(model)
    inp = {}
    for item in kv:
        k, _, v = item.partition("=")
        if not k or v == "":
            die(f"bad argument {item!r}, want key=value")
        inp[k] = coerce(parse_value(v) if not os.path.isfile(v) else v, k, schema)
    missing = [r for r in schema["required"] if r not in inp]
    if missing:
        die(f"{model}: missing required input(s): {', '.join(missing)}\nsee: rep schema {model}")
    body = req(f"/models/{model}/predictions", "POST",
               {"input": inp} if wait else {"input": inp, "prefer": "lowest-latency"})
    if wait:
        body = req(f"/predictions/{body['id']}")
        while body["status"] in ("starting", "processing"):
            time.sleep(2 if body["status"] == "processing" else 0.5)
            body = req(f"/predictions/{body['id']}")
        if body["status"] != "succeeded":
            die(f"{model} run {body['status']}: {body.get('error') or body.get('logs', '')[-400:]}")
    out = body["output"]
    files = save_output(out, model if download is None else download, model)
    if json_out:
        print(json.dumps({"urls": files if files else out, "status": body["status"], "id": body["id"]}, indent=1))
        return
    for f in files:
        print(f)
    print(body.get("logs", "").rsplit("\n", 1)[-1][:200], file=sys.stderr)  # last metric line


def save_output(out, slug, model):
    urls = out if isinstance(out, list) else [out]
    if not urls or not all(isinstance(u, str) and u.startswith(("http", "data:")) for u in urls):
        return []
    OUTROOT.mkdir(parents=True, exist_ok=True)
    d = OUTROOT / f"{slug.replace('/', '__')}_{time.strftime('%Y%m%d-%H%M%S')}"
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, u in enumerate(urls):
        if u.startswith("data:"):
            b64 = u.split("base64,", 1)[1]
            paths.append(str(d / f"out_{i}.png"))
            (d / f"out_{i}.png").write_bytes(base64.b64decode(b64))
            continue
        ext = Path(u.split("?")[0]).suffix or ".bin"
        p = d / f"out_{i}{ext}"
        urllib.request.urlretrieve(u, p)
        paths.append(str(p))
    print(f"model={model} slug={slug}", file=sys.stderr)
    return paths


# ---- wiring ----

def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd = argv[0]
    if cmd == "schema":
        as_json = "--json" in argv
        cmd_schema(argv[1], as_json)
    elif cmd in ("run", "infer"):
        rest, download, json_out, wait = argv[2:], None, False, True
        kv = []
        for a in rest:
            if a == "--download":
                download = rest[rest.index(a) + 1]
            elif a == "--json":
                json_out = True
            elif a == "--no-wait":
                wait = False
            elif "=" in a:
                kv.append(a)
        download = download or (argv[1].split("/")[-1] if not json_out else None)
        cmd_run(argv[1], kv, download, json_out, wait)
    else:
        die(f"unknown command {cmd}\n{__doc__}")


if __name__ == "__main__":
    main()
