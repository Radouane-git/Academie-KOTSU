"""La démo recalculée pour un jour donné, servie au navigateur à la place de site/demo.json.
Un test qui se place à une date fixe ne dépend plus du jour où la démo du site a été régénérée."""
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import demo_data  # noqa: E402


def demo_du(jour="2026-12-15"):
    return json.dumps(demo_data.demo(datetime.date.fromisoformat(jour)), ensure_ascii=False)


async def sert_demo(ctx, jour="2026-12-15"):
    corps = demo_du(jour)

    async def rend(route): await route.fulfill(status=200, content_type="application/json", body=corps)
    await ctx.route("**/demo.json*", rend)
