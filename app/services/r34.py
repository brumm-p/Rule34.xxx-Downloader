import os
import httpx
import xml.etree.ElementTree as ET
from typing import List, Dict, Any

class Rule34API:
    API_URL = "https://rule34.xxx/index.php?page=dapi&s=post&q=index"

    @staticmethod
    async def get_posts(tags: str, pid: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        # Sanitize tags
        processed_tags = tags.replace(' ', '+').replace('*', '%2a')

        # Try multiple URLs/formats as the API can be picky
        urls = [
            f"https://api.rule34.xxx/index.php?page=dapi&s=post&q=index&tags={processed_tags}&pid={pid}&limit={limit}&json=1",
            f"https://rule34.xxx/index.php?page=dapi&s=post&q=index&tags={processed_tags}&pid={pid}&limit={limit}&json=1",
            f"https://rule34.xxx/index.php?page=dapi&s=post&q=index&tags={processed_tags}&pid={pid}&limit={limit}"
        ]

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
        }

        async with httpx.AsyncClient() as client:
            for url in urls:
                try:
                    response = await client.get(url, headers=headers, follow_redirects=True, timeout=10.0)
                    if response.status_code == 200:
                        if "json=1" in url:
                            try:
                                data = response.json()
                                if isinstance(data, list):
                                    return data
                            except:
                                pass

                        # Fallback to XML
                        try:
                            root = ET.fromstring(response.text)
                            posts = [post.attrib for post in root.findall('post')]
                            if posts:
                                return posts
                        except:
                            pass
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    print(f"Error fetching from {url}: {e}")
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
