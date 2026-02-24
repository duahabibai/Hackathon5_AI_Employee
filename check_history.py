import aiohttp
import asyncio
import json

async def check_history(email):
    url = "http://localhost:8000/get_customer_history"
    data = {
        "customer_email": email
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=data) as response:
            result = await response.json()
            print(json.dumps(result, indent=2))

if __name__ == "__main__":
    import sys
    email = sys.argv[1] if len(sys.argv) > 1 else "user@example.com"
    asyncio.run(check_history(email))
