import os
import re
import asyncio
import aiohttp
import logging
from pyrogram import Client
from pymongo import MongoClient

# --- CONFIGURATION ---
API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION_STRING = os.environ.get("SESSION_STRING") # User String to send commands
DOWNLOADER_CHAT_ID = int(os.environ.get("DOWNLOADER_CHAT_ID")) # Group ID
MONGO_URL = os.environ.get("MONGO_URL")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Scheduler")

mongo_client = MongoClient(MONGO_URL)
db = mongo_client["Anime_Scheduler"]
history_col = db["download_history"]

app = Client("scheduler_session", api_id=API_ID, api_hash=API_HASH, session_string=SESSION_STRING)

def parse_anime_list():
    if not os.path.exists("anime.list"): return []
    anime_data = []
    with open("anime.list", "r", encoding="utf-8") as f:
        lines = f.readlines()
    pattern = re.compile(r"^\[([a-zA-Z0-9\-]+)\]\s+(.+)$")
    for line in lines:
        match = pattern.match(line.strip())
        if match:
            anime_data.append({"uuid": match.group(1), "title": match.group(2)})
    return anime_data

async def check_pahe_latest(uuid):
    url = f"https://animepahe.si/api?m=release&id={uuid}&sort=episode_desc&page=1"
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get('data'): return float(data['data'][0]['episode'])
        except Exception as e:
            logger.error(f"API Error: {e}")
    return None

async def process_anime():
    logger.info("🔄 Checking list...")
    anime_list = parse_anime_list()
    
    for anime in anime_list:
        title = anime["title"]
        uuid = anime["uuid"]
        
        latest_ep = await check_pahe_latest(uuid)
        if not latest_ep: continue

        db_key = {"title": title, "episode": latest_ep}
        if not history_col.find_one(db_key):
            logger.info(f"🆕 Found: {title} - Ep {latest_ep}")
            
            # SEND COMMAND (Sub Only, 1080p)
            command = f'/batch -a "{title}" -e {int(latest_ep)} -r 1080'
            
            try:
                await app.send_message(DOWNLOADER_CHAT_ID, command)
                history_col.insert_one(db_key)
                logger.info(f"🚀 Sent: {command}")
            except Exception as e:
                logger.error(f"❌ Send Error: {e}")
        
        await asyncio.sleep(2)

async def main():
    async with app:
        print("✅ Scheduler Online.")
        while True:
            await process_anime()
            print("💤 Sleeping 10 mins...")
            await asyncio.sleep(600)

if __name__ == "__main__":
    app.run(main())
