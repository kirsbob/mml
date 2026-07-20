import urllib.request, json

def get(path):
    r = urllib.request.urlopen(f'http://localhost:8000{path}')
    return json.loads(r.read())

print("=== Funds ===")
data = get('/api/v1/funds')['data']
for f in data:
    print(f"  {f['code']} - {f['name']} ({f['fund_type']})")

print("\n=== Account ===")
acc = get('/api/v1/trading/account')['data']
print(f"  Cash: {acc['cash_balance']:.2f}")
print(f"  Total: {acc['total_value']:.2f}")
print(f"  Return: {acc['return_pct']:.2f}%")

print("\n=== Positions ===")
positions = get('/api/v1/trading/positions')['data']
for p in positions:
    print(f"  Fund {p['fund_id']}: value={p['current_value']:.2f}, return={p['return_pct']:.1f}%")
