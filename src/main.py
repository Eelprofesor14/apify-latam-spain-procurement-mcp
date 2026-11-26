"""Apify PPE HTTP-only Actor: LATAM & Spain Public Procurement Monitor (MCP-Ready)."""
from __future__ import annotations

import asyncio
import httpx
from apify import Actor
from .parser import parse_procurement_payload


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        feeds = [str(u).strip() for u in (inp.get("feedUrls") or []) if str(u).strip()]
        keywords = [str(k).strip() for k in (inp.get("keywords") or []) if str(k).strip()]
        max_items = max(1, min(1000, int(inp.get("maxItems", 100))))

        if hasattr(Actor, "charge"):
            try:
                await Actor.charge(event_name="actor-start", count=1)
            except Exception:
                pass

        pushed = 0
        async with httpx.AsyncClient(follow_redirects=True, timeout=20.0) as client:
            for url in feeds:
                if pushed >= max_items:
                    break
                try:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    tenders = parse_procurement_payload(resp.text, str(resp.url), keywords)
                    for t in tenders:
                        if pushed >= max_items:
                            break
                        await Actor.push_data(t)
                        pushed += 1
                        if hasattr(Actor, "charge"):
                            try:
                                await Actor.charge(event_name="tender-extracted", count=1)
                            except Exception:
                                pass
                except Exception as exc:
                    Actor.log.warning(f"Failed feed {url}: {exc}")

        await Actor.set_value("SUMMARY", {"feeds_checked": len(feeds), "tenders_extracted": pushed})


if __name__ == "__main__":
    asyncio.run(main())
