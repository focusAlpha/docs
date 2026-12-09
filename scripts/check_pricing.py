#!/usr/bin/env python3
"""Check that the plan, price, credit and rate-limit numbers the docs print are the ones billing charges (FOC-911).

scripts/billing-facts.json is a copy of what billing charges and grants: its `pricing` block is the data API's own
price table (GET /v1/billing/pricing, the one the app prints and Checkout charges from); the rest is copied from the
code that enforces it (rate limits, the free grant, per-call costs, the app's task prices). The website keeps the same
file (src/data/billing-facts.json). This script fails when a number the docs print is not the file's:

    python3 scripts/check_pricing.py           # the docs against billing-facts.json, offline
    python3 scripts/check_pricing.py --live    # also billing-facts.json against the live price table
                                               # (PRICING_URL to point it at another API)
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FACTS = json.loads((ROOT / "scripts" / "billing-facts.json").read_text())


def n(x):
    return f"{x:,}"


def usd(minor):
    return f"${minor / 100:,.0f}"


def plan(slug):
    return next(p for p in FACTS["pricing"]["plans"] if p["plan"] == slug)


def expected():
    """Each page and the strings it must carry, every number built from billing-facts.json."""
    ex, pro, pack = plan("explore"), plan("pro"), FACTS["pricing"]["topup"]["packs"][0]
    rpm, app, call = FACTS["requestsPerMinute"], FACTS["appActions"], FACTS["dataCall"]
    priced = lambda o: f"{usd(o['prices']['monthly']['amountMinor'])} a month, or {usd(o['prices']['annual']['perMonthMinor'])} a month billed yearly ({usd(o['prices']['annual']['amountMinor'])})"
    return {
        "concepts/plans-credits.mdx": [
            f"| Price | Free, no card | {priced(ex)} | {priced(pro)} |",
            f"| Credits | {n(FACTS['freePlan']['credits'])}, one-time | {n(ex['monthlyCredits'])} per month | {n(pro['monthlyCredits'])} per month |",
            f"unused credits roll over for {pro['rolloverMonths']} months",
            f"| Rate limit | {rpm['free']} requests/min | {rpm['explore']} requests/min | {rpm['pro']} requests/min | {rpm['enterprise']} requests/min |",
            f"| {n(pack['credits'])} credits | {usd(pack['amountMinor'])} |",
            f"**last {FACTS['pricing']['topup']['validMonths']} months**",
            f"| **{call['lookup']}** | Company registry",
            f"| **{call['heavy']}** | Semantic retrieval",
            f"| **{call['standard']}** | Everything else",
            f"| A question in the portal chat | {app['question']}, plus its data lookups |",
            f"| A question on a model | {app['modelQuestion']}, plus its data lookups |",
            f"| A model update (add a quarter, rebuild) | {app['modelUpdate']}, plus its data lookups |",
            f"| A new model | {app['modelBuild']}, plus its data lookups |",
            f"| The first research read on a company | {app['researchFirstRead']}, plus its data lookups |",
            f"| A Screener Ask run | {app['screenerAsk']}, lookups included |",
            f"| A Risk agent (Sentinel) review | {app['riskReview']},",
        ],
        "concepts/rate-limits.mdx": [
            f"| Free trial | {rpm['free']} |",
            f"| Explorer | {rpm['explore']} |",
            f"| Pro | {rpm['pro']} |",
            f"| Fund | {rpm['enterprise']} |",
        ],
        "quickstart.mdx": [f"**Free plan with {n(FACTS['freePlan']['credits'])} credits**"],
    }


def check_docs():
    problems = []
    for page, needles in expected().items():
        text = (ROOT / page).read_text()
        problems += [f"{page}: does not say {needle!r}" for needle in needles if needle not in text]
    return problems


def check_live():
    url = os.environ.get("PRICING_URL", "https://api.focusalpha.ai/v1/billing/pricing")
    live = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=30).read())
    diffs = []

    def cmp(a, b, at):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b)):
                cmp(a.get(k), b.get(k), f"{at}.{k}")
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            for i, (x, y) in enumerate(zip(a, b)):
                cmp(x, y, f"{at}.{i}")
        elif a != b:
            diffs.append(f"{at}: docs {json.dumps(a)}, billing {json.dumps(b)}")

    cmp(FACTS["pricing"], live, "pricing")
    return [f"billing-facts.json differs from {url}: {d}" for d in diffs]


if __name__ == "__main__":
    problems = check_docs() + (check_live() if "--live" in sys.argv else [])
    if problems:
        print(f"Pricing check failed ({len(problems)}):", *problems, sep="\n", file=sys.stderr)
        sys.exit(1)
    print("pricing: the docs print billing's numbers" + (", and billing-facts.json matches the live table" if "--live" in sys.argv else ""))
