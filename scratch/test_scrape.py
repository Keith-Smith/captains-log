import requests
from bs4 import BeautifulSoup
import re

session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
})

def inspect_entity(cat, eid):
    url = f'https://www.wowhead.com/{cat}={eid}'
    res = session.get(url, timeout=10)
    print(f'=== INSPECTING {cat}={eid} ===')
    soup = BeautifulSoup(res.text, 'html.parser')
    
    # 1. Meta og:title and og:description
    og_title = soup.find('meta', property='og:title')
    og_desc = soup.find('meta', property='og:description')
    print('og:title:', og_title['content'] if og_title else 'None')
    print('og:description:', og_desc['content'] if og_desc else 'None')
    
    # 2. Heading / H1
    h1 = soup.find('h1', class_='heading-size-1')
    print('H1:', h1.text.strip() if h1 else 'None')
    
    # 3. Quest objectives or text blocks
    # Wowhead quest page often has class="text" or objective text inside markup
    markup = soup.find('div', id='markup-objective-1') or soup.find('div', class_='text')
    if markup:
        print('Markup/Text sample:', markup.text.strip()[:200])

    # 4. Look for listview script data (bosses, NPCs, mobs, quest objectives, etc)
    listviews = re.findall(r'new Listview\((.*?)\);', res.text, re.DOTALL)
    print(f'Found {len(listviews)} Listview instantiations.')
    for lv in listviews[:8]:
        id_match = re.search(r'id:\s*[\'"]([^\'"]+)[\'"]', lv)
        name_match = re.search(r'name:\s*[\'"]([^\'"]+)[\'"]', lv)
        lv_id = id_match.group(1) if id_match else 'unknown'
        lv_name = name_match.group(1) if name_match else 'unknown'
        print(f'  Listview id={lv_id}, name={lv_name}')
        # Extract names from data array inside Listview
        data_names = re.findall(r'"name"\s*:\s*"([^"]+)"', lv)
        if data_names:
            print(f'    Names inside listview ({len(data_names)}):', data_names[:8])
            
    # 5. Check for comments
    comments = re.findall(r'"body"\s*:\s*"(.*?)"', res.text)
    print(f'Found {len(comments)} comments.')
    for c in comments[:2]:
        try:
            clean_c = c.encode('utf-8').decode('unicode_escape', errors='ignore')
            clean_c = re.sub(r'<[^>]+>', '', clean_c)
            clean_c = re.sub(r'\s+', ' ', clean_c).strip()
            print('  Comment sample:', clean_c[:150])
        except Exception:
            pass

inspect_entity('zone', '3713')
inspect_entity('quest', '1643')
inspect_entity('npc', '17977')
