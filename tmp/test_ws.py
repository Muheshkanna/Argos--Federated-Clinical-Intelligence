import asyncio
import websockets
import json

async def test():
    uri = "ws://localhost:8000/ws"
    try:
        async with websockets.connect(uri) as websocket:
            print("Successfully connected!")
            greeting = await websocket.recv()
            print(f"Received: {json.loads(greeting)['type']}")
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test())
