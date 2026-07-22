import asyncio, importlib, json
ak = importlib.import_module('akshare')

async def show(name, func):
    try:
        df = await asyncio.wait_for(asyncio.to_thread(getattr(ak, func)), timeout=15)
        tail_cols = {k: str(v) for k, v in df.iloc[-1].to_dict().items()}
        print(f"{name}: cols={list(df.columns)}, last={json.dumps(tail_cols, ensure_ascii=False)[:200]}")
    except Exception as e:
        print(f"{name}: {type(e).__name__}")

async def main():
    for n, f in [("pmi", "macro_china_pmi"), ("gdp", "macro_china_gdp"), ("m2", "macro_china_money_supply"), ("shibor", "macro_china_shibor_all"), ("fx", "fx_spot_quote"), ("gold", "spot_golden_benchmark_sge")]:
        await show(n, f)

asyncio.run(main())
