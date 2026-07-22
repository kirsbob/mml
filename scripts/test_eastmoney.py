import urllib.request
import json
import re

codes = ['000043', '011036', '025660', '026563', '007827', '008987', '019671', '012789']
for code in codes:
    url = f'https://fund.eastmoney.com/pingzhongdata/{code}.js'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        resp = urllib.request.urlopen(req, timeout=20)
        text = resp.read().decode('utf-8')
        m = re.search(r'var Data_netWorthTrend = (\[.+?\]);', text, re.DOTALL)
        if m:
            trend = json.loads(m.group(1))
            last = trend[-1]
            from datetime import datetime
            d = datetime.fromtimestamp(last['x'] / 1000).strftime('%Y-%m-%d')
            print(f'{code}: {d} nav={last["y"]}')
    except Exception as e:
        print(f'{code}: {e}')
