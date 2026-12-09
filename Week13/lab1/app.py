from flask import Flask, abort, jsonify, request

VERSION = "2026-08-31"  # bump to invalidate CDN/client cache on pricing changes
# (included_quota, usd_per_1k_calls_over)
T = {
    "free": (10_000, 0.50),
    "pro": (1_000_000, 0.30),
    "ent": (None, 0.10),
}
# shortcut: in-memory call counter, replace with Redis/DB when running multiple workers
USAGE_COUNTS: dict[str, int] = {}

app = Flask(__name__)


def _call_count(cid: str) -> int:
    return USAGE_COUNTS.get(cid, 0)


@app.get("/api/v1/pricing")
def get_pricing():
    r = jsonify({"v": VERSION, "tiers": T})
    r.headers["X-Pricing-Version"] = VERSION
    r.headers["Cache-Control"] = "public, max-age=60"
    return r


@app.get("/api/v1/usage/<cid>")
def get_usage(cid: str):
    info = T.get(request.args.get("tier", "free"))
    if info is None:
        abort(400)
    q, rate = info
    calls = _call_count(cid)
    billable = 0 if q is None else max(0, calls - q)
    r = jsonify(
        {
            "cid": cid,
            "calls": calls,
            "cost_usd": round(billable / 1000 * rate, 4),
            "v": VERSION,
        }
    )
    r.headers["Cache-Control"] = "no-store"
    return r
