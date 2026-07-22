import asyncio
from fastapi.testclient import TestClient

# Test the reset-password endpoint directly
async def main():
    from src.api.v1.endpoints.auth import router
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(router)
    
    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r1 = await c.post("/auth/forgot-password", json={"email": "demo@fundpilot.ai"})
        print(f"Step1: {r1.status_code} token={r1.json().get('reset_token','')[:8] if r1.status_code==200 else 'error'}")
        
        if r1.status_code == 200:
            token = r1.json()["reset_token"]
            r2 = await c.post("/auth/reset-password", json={"token": token, "new_password": "test"})
            print(f"Step2: {r2.status_code} {r2.text[:300]}")

asyncio.run(main())
