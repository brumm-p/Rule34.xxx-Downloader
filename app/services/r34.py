import os
import httpx
import xml.etree.ElementTree as ET
from typing import List, Dict, Any

class Rule34API:
    API_URL = "https://rule34.xxx/index.php?page=dapi&s=post&q=index"

    @staticmethod
    async def get_posts(tags: str, pid: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        # Use api.rule34.xxx and json=1 which is often more reliable
        url = f"https://api.rule34.xxx/index.php?page=dapi&s=post&q=index&tags={tags}&pid={pid}&limit={limit}&json=1"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
        }
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, headers=headers, follow_redirects=True)
                if response.status_code == 200:
                    try:
                        return response.json()
                    except:
                        # Fallback to XML if JSON fails
                        root = ET.fromstring(response.text)
                        return [post.attrib for post in root.findall('post')]
            except Exception as e:
                print(f"Error fetching posts: {e}")
        return []

    @staticmethod
    async def get_post_count(tags: str) -> int:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{Rule34API.API_URL}&tags={tags}&limit=0",
                headers={"User-Agent": "Mozilla/5.0"}
            )
            if response.status_code != 200:
                return 0

            root = ET.fromstring(response.text)
            return int(root.attrib.get('count', 0))

async def download_file(url: str, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    async with httpx.AsyncClient() as client:
        # Set referer and cookies as seen in the original C# code
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
            "Referer": "https://rule34.xxx/"
        }
        cookies = {
            "gdpr": "1",
            "gdpr-consent": "1"
        }
        async with client.stream("GET", url, headers=headers, cookies=cookies) as response:
            if response.status_code == 200:
                with open(path, "wb") as f:
                    async for chunk in response.aiter_bytes():
                        f.write(chunk)
                return True
    return False
