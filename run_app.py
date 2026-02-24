import asyncio
import logging
from src.agent.mcp_server import CustomerSuccessMCPServer

async def start():
    logging.basicConfig(level=logging.INFO)
    server = CustomerSuccessMCPServer()
    # Host on all interfaces to allow access from local/docker if needed
    await server.run_server(host='0.0.0.0', port=8000)

if __name__ == "__main__":
    try:
        asyncio.run(start())
    except KeyboardInterrupt:
        pass