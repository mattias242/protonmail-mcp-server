"""Timing for performance tests that tolerates slow and loaded machines.

An absolute limit ("under 1 s") calibrated on a fast Mac fails on a
slow or loaded CI machine even when the code is linear. The tests should
instead compare measurements made on the same machine at the same moment:

- ``assert_linear``: the same work for n and 4n. Linear gives ≈ 4 times as
  long, quadratic ≈ 16. The limit 8 (half-way, geometrically) gives
  a margin both ways. Size the input so that a quadratic variant
  really is dominated by the quadratic part at 4n — copying strings
  is cheap per byte and shows only when the lines/the text are long.
- ``assert_cheaper_than``: the work against a reference work that has to be
  done anyway (e.g. parsing the message once).

Every measurement is made several times and the fastest counts: a temporary
delay (GC, another process) only makes a single measurement slower.
Short measurements are repeated until together they have taken MIN_TOTAL seconds (at most
MAX_RUNS times), since a single scheduling interruption on a loaded
machine can otherwise be as long as the whole measurement. If the ratio is too high
both sizes are measured again (at most ATTEMPTS rounds) and the fastest times
so far are compared: temporary load gives a high ratio once, quadratic code
gives it every time.
"""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

T = TypeVar("T")

FACTOR = 4
MAX_RATIO = 8.0
REPEATS = 3
MIN_TOTAL = 0.25
MAX_RUNS = 50
ATTEMPTS = 3
# Times shorter than this are not measured precisely enough for a ratio
FLOOR = 0.005


def _more(runs: int, total: float, repeats: int) -> bool:
    return runs < repeats or (total < MIN_TOTAL and runs < MAX_RUNS)


def best_time(func: Callable[[], Any], repeats: int = REPEATS) -> float:
    best, total, runs = float("inf"), 0.0, 0
    while _more(runs, total, repeats):
        start = time.perf_counter()
        func()
        elapsed = time.perf_counter() - start
        best, total, runs = min(best, elapsed), total + elapsed, runs + 1
    return best


async def best_time_async(func: Callable[[], Awaitable[Any]], repeats: int = REPEATS) -> float:
    best, total, runs = float("inf"), 0.0, 0
    while _more(runs, total, repeats):
        start = time.perf_counter()
        await func()
        elapsed = time.perf_counter() - start
        best, total, runs = min(best, elapsed), total + elapsed, runs + 1
    return best


def _ratio_message(n: int, small: float, big: float, factor: int) -> str:
    ratio = big / max(small, FLOOR)
    return (
        f"{factor} gånger så stor indata tog {ratio:.1f} gånger så lång tid "
        f"({small:.3f} s för n={n}, {big:.3f} s för n={n * factor}) — "
        f"linjärt ≈ {factor}, kvadratiskt ≈ {factor * factor}"
    )


def assert_linear(
    func: Callable[[T], Any],
    make_input: Callable[[int], T],
    n: int,
    *,
    factor: int = FACTOR,
    max_ratio: float = MAX_RATIO,
    repeats: int = REPEATS,
) -> None:
    """Run ``func(make_input(n))`` and ``func(make_input(factor * n))`` and
    require the time to grow linearly. The input is built outside the measured time.

    Choose n so that the small measurement takes at least a few tens of milliseconds
    on a fast machine; otherwise fixed costs and measurement noise dominate.
    """
    small_input, big_input = make_input(n), make_input(n * factor)
    small = big = float("inf")
    for _ in range(ATTEMPTS):
        small = min(small, best_time(lambda: func(small_input), repeats))
        big = min(big, best_time(lambda: func(big_input), repeats))
        print("tidsmätning:", _ratio_message(n, small, big, factor))
        if big / max(small, FLOOR) < max_ratio:
            return
    raise AssertionError(_ratio_message(n, small, big, factor))


async def assert_linear_async(
    func: Callable[[T], Awaitable[Any]],
    make_input: Callable[[int], T],
    n: int,
    *,
    factor: int = FACTOR,
    max_ratio: float = MAX_RATIO,
    repeats: int = REPEATS,
) -> None:
    """Like ``assert_linear`` for a coroutine function."""
    small_input, big_input = make_input(n), make_input(n * factor)
    small = big = float("inf")
    for _ in range(ATTEMPTS):
        small = min(small, await best_time_async(lambda: func(small_input), repeats))
        big = min(big, await best_time_async(lambda: func(big_input), repeats))
        print("tidsmätning:", _ratio_message(n, small, big, factor))
        if big / max(small, FLOOR) < max_ratio:
            return
    raise AssertionError(_ratio_message(n, small, big, factor))


def assert_cheaper_than(elapsed: float, reference: float, max_ratio: float, what: str) -> None:
    """Require ``elapsed`` to be at most ``max_ratio`` times the reference work."""
    ratio = elapsed / max(reference, FLOOR)
    print(f"tidsmätning: {what} {elapsed:.4f} s, referens {reference:.4f} s, kvot {ratio:.1f}")
    assert ratio < max_ratio, (
        f"{what} tog {elapsed:.3f} s, {ratio:.1f} gånger referensarbetet "
        f"({reference:.3f} s); högst {max_ratio} gånger"
    )
