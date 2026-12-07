import requests
import re
from bs4 import BeautifulSoup

def test_fetch_wowhead_rich_context(category: str, entity_id: str):
    url = f"https://www.wowhead.com/{category}={entity_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1"
    }

    print(f"\n================ FETCHING: {url} ================")
    session = requests.Session()
    response = session.get(url, headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")

    if response.status_code != 200:
        return

    soup = BeautifulSoup(response.text, "html.parser")

    # 1. Page Title & Clean Name
    og_title = soup.find("meta", property="og:title")
    title_str = og_title["content"] if og_title and "content" in og_title.attrs else ""
    clean_name = title_str.split(" - ")[0].strip()

    # 2. Description / Objectives
    og_desc = soup.find("meta", property="og:description")
    summary = og_desc["content"] if og_desc and "content" in og_desc.attrs else ""

    # 3. Extract Top User Comments from JS g_comments / lv_comments or body patterns
    comments = []
    raw_bodies = re.findall(r'"body"\s*:\s*"(.*?)"', response.text)
    for b in raw_bodies:
        try:
            clean_c = b.encode('utf-8').decode('unicode_escape', errors='ignore')
            clean_c = re.sub(r'<[^>]+>', '', clean_c)
            clean_c = clean_c.replace('\\"', '"').replace('\n', ' ').strip()
            if len(clean_c) > 60 and "http" not in clean_c[:30]:
                comments.append(clean_c)
        except Exception:
            pass

    print(f"Clean Name: {clean_name}")
    print(f"Meta Summary: {summary}")
    print(f"Extracted Top Comments ({len(comments)} found):")
    for i, c in enumerate(comments[:3]):
        safe_c = c[:200].encode('ascii', 'ignore').decode('ascii')
        print(f"  [{i+1}] {safe_c}...")

if __name__ == "__main__":
    test_fetch_wowhead_rich_context("quest", "1643")
    test_fetch_wowhead_rich_context("npc", "17977")
    test_fetch_wowhead_rich_context("zone", "3713")
