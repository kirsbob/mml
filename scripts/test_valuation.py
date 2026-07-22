from src.trading.tail_market_pipeline import run_tail_market_valuation
result = run_tail_market_valuation()
print(f'Total value: {result["total_value"]}')
print(f'Total est PnL: {result["total_estimated_pnl"]}')
print(f'Alerts: {result["alert_count"]}')
for d in result['details']:
    src = d['data_source'][:25]
    chg = f'{d["estimated_change_pct"]:+.2f}%'
    pnl = f'{d["estimated_pnl"]:+.2f}'
    print(f'  {d["fund_code"]}: {chg:>8} PnL={pnl:>10} | {src} | {d["action"]}')
print('By type:', {k: round(v, 1) for k, v in result['by_asset_type'].items()})
