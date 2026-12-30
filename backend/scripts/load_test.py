"""Many pretend visitors at once, to see how fast the backend stays. For your own computer.

    python -m scripts.load_test --visitors 50 --seconds 20

Start the backend with REQUESTS_PER_MINUTE=1000000 first, or it will rightly refuse most
of these requests. It only reads, so it changes no data.
"""

import argparse
import asyncio
import json
import random
import statistics
import time
from collections import defaultdict

import httpx
import websockets

BASE = "http://localhost:8000/api/v1"


async def pages(client: httpx.AsyncClient) -> tuple[list[tuple[str, str]], str]:
    """The addresses a visitor opens on the way to choosing seats."""
    for city in (await client.get("/cities")).raise_for_status().json():
        where = f"city_id={city['id']}"
        movies = (await client.get(f"/movies?section=showing&{where}")).json()["items"]
        if not movies:
            continue
        movie = movies[0]["id"]
        theatres = (await client.get(f"/movies/{movie}/shows?{where}")).json()["theatres"]
        show = theatres[0]["shows"][0]["id"]
        return [
            ("Movie list", f"/movies?section=showing&{where}"),
            ("Best theatres", f"/theatres/recommended?{where}"),
            ("Movie", f"/movies/{movie}?{where}"),
            ("Showtimes", f"/movies/{movie}/shows?{where}"),
            ("Seat map", f"/shows/{show}/seats"),
        ], show
    raise SystemExit("Add shows first: python -m scripts.seed --demo-accounts")


async def visit(client, addresses, ends: float, times: dict, wrong: dict) -> None:
    while time.monotonic() < ends:
        for name, path in addresses:
            started = time.perf_counter()
            try:
                status = (await client.get(path)).status_code
            except httpx.HTTPError as exc:
                status = type(exc).__name__
            times[name].append((time.perf_counter() - started) * 1000)
            if status != 200:
                wrong[status] += 1
        await asyncio.sleep(random.uniform(0.1, 0.4))


async def watch(show: str, ends: float, seen: list) -> None:
    """Someone with the live seat map open."""
    async with websockets.connect(f"{BASE.replace('http', 'ws', 1)}/ws/shows/{show}") as live:
        if json.loads(await live.recv())["type"] == "state":
            seen.append(1)
        await asyncio.sleep(max(0, ends - time.monotonic()))


async def main() -> None:
    parser = argparse.ArgumentParser(description="Try the backend with many visitors")
    parser.add_argument("--visitors", type=int, default=50)
    parser.add_argument("--seconds", type=int, default=20)
    options = parser.parse_args()
    limits = httpx.Limits(max_connections=options.visitors)
    async with httpx.AsyncClient(base_url=BASE, timeout=30, limits=limits) as client:
        addresses, show = await pages(client)
        times, wrong, seen = defaultdict(list), defaultdict(int), []
        ends = time.monotonic() + options.seconds
        people = [visit(client, addresses, ends, times, wrong) for _ in range(options.visitors)]
        # The backend allows 60 new live connections a minute from one address.
        people += [watch(show, ends, seen) for _ in range(min(options.visitors, 50))]
        failed = [r for r in await asyncio.gather(*people, return_exceptions=True) if r]
    total = sum(map(len, times.values()))
    print(f"{options.visitors} visitors, {total} requests, {total / options.seconds:.0f} a second")
    print(f"{'Page':<15}{'Middle':>9}{'95 in 100':>12}{'Slowest':>10}")
    for name, values in times.items():
        middle, worst = statistics.median(values), max(values)
        slow = statistics.quantiles(values, n=20)[-1]
        print(f"{name:<15}{middle:>6.0f} ms{slow:>9.0f} ms{worst:>7.0f} ms")
    print(f"Live seat maps open: {len(seen)}, failed: {len(failed)}")
    print(f"Problems: {dict(wrong) or 'none'}")


if __name__ == "__main__":
    asyncio.run(main())
