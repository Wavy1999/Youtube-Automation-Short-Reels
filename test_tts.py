import asyncio
import edge_tts

async def t():
    c = edge_tts.Communicate("test", "en-US-ChristopherNeural")
    await c.save("test.mp3")

asyncio.run(t())