from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timedelta

from src.core.container import container

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def _collect_funds() -> None:
    coordinator = await container.get_data_coordinator()
    result = await coordinator.collect_all_funds()
    print(f"Funds: {result.success} success, {result.failed} failed, {result.duration:.1f}s")
    for err in result.errors[:10]:
        print(f"  ERROR: {err}", file=sys.stderr)


async def _collect_navs(code: str | None, days: int, concurrency: int) -> None:
    coordinator = await container.get_data_coordinator()
    start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d") if days else None
    if code:
        result = await coordinator.collect_fund_nav(code, start_date=start)
        print(f"NAV {code}: {result.success} records, {result.failed} failed, {result.duration:.1f}s")
    else:
        results = await coordinator.collect_all_navs(start_date=start, concurrency=concurrency)
        total_success = sum(r.success for r in results)
        total_failed = sum(r.failed for r in results)
        print(f"All NAVs: {total_success} records, {total_failed} failed across {len(results)} funds")


async def _collect_indices() -> None:
    coordinator = await container.get_data_coordinator()
    result = await coordinator.collect_all_indices()
    print(f"Indices: {result.success} success, {result.failed} failed, {result.duration:.1f}s")


async def _collect_index_history(code: str | None, days: int, concurrency: int) -> None:
    coordinator = await container.get_data_coordinator()
    start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d") if days else None
    if code:
        result = await coordinator.collect_index_history(code, start_date=start)
        print(f"Index {code}: {result.success} records, {result.failed} failed, {result.duration:.1f}s")
    else:
        results = await coordinator.collect_all_index_histories(start_date=start, concurrency=concurrency)
        total_success = sum(r.success for r in results)
        total_failed = sum(r.failed for r in results)
        print(f"All indices: {total_success} records, {total_failed} failed across {len(results)} indices")


async def _collect_all(days: int, concurrency: int) -> None:
    logger.info("Starting full data collection (last %d days)...", days)
    await _collect_funds()
    await _collect_indices()
    await _collect_navs(None, days, concurrency)
    await _collect_index_history(None, days, concurrency)
    logger.info("Full collection complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="FundPilot AI Data Collector")
    parser.add_argument("command", nargs="?", default="all", choices=["funds", "navs", "indices", "index-history", "all"])
    parser.add_argument("--code", "-c", help="Fund or index code")
    parser.add_argument("--days", "-d", type=int, default=365, help="Days of history to fetch")
    parser.add_argument("--concurrency", "-p", type=int, default=5, help="Concurrent fetch count")

    args = parser.parse_args()

    commands = {
        "funds": _collect_funds,
        "navs": lambda: _collect_navs(args.code, args.days, args.concurrency),
        "indices": _collect_indices,
        "index-history": lambda: _collect_index_history(args.code, args.days, args.concurrency),
        "all": lambda: _collect_all(args.days, args.concurrency),
    }

    asyncio.run(commands[args.command]())


if __name__ == "__main__":
    main()
