import requests
from bs4 import BeautifulSoup
import re

ZONE_ID_MAP = {'3714': '3713'}

session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
})

def fetch_wowhead_context(category: str, entity_id: str) -> dict:
    target_id = entity_id
    if category == 'zone' and entity_id in ZONE_ID_MAP:
        target_id = ZONE_ID_MAP[entity_id]

    url = f'https://www.wowhead.com/{category}={target_id}'
    print('Fetching:', url)
    res = session.get(url, timeout=10)
    if res.status_code == 200:
        soup = BeautifulSoup(res.text, 'html.parser')
        og_title = soup.find('meta', property='og:title')
        raw_title = og_title['content'] if og_title and 'content' in og_title.attrs else ''
        clean_name = raw_title.split(' - ')[0].strip()

        og_desc = soup.find('meta', property='og:description')
        lore_summary = og_desc['content'] if og_desc and 'content' in og_desc.attrs else 'No official summary available.'

        quest_objective = ''
        markup_div = soup.find('div', id='markup-objective-1') or soup.find('div', class_='text')
        if markup_div:
            obj_text = markup_div.text.strip()
            if obj_text and len(obj_text) > 10:
                quest_objective = re.sub(r'\s+', ' ', obj_text)[:300]

        mobs_and_bosses = []
        listviews = re.findall(r'new Listview\((.*?)\);', res.text, re.DOTALL)
        for lv in listviews:
            id_match = re.search(r'id:\s*[\'"]([^\'"]+)[\'"]', lv)
            lv_id = id_match.group(1) if id_match else ''
            if lv_id in ['npcs', 'bosses', 'objective-of']:
                names = re.findall(r'"name"\s*:\s*"([^"]+)"', lv)
                for n in names:
                    if n not in mobs_and_bosses and not n.startswith('http'):
                        mobs_and_bosses.append(n)
        
        boss_mobs_text = ', '.join(mobs_and_bosses[:8]) if mobs_and_bosses else 'None explicitly listed.'

        extracted_comments = []
        raw_bodies = re.findall(r'"body"\s*:\s*"(.*?)"', res.text)
        for b in raw_bodies:
            try:
                clean_c = b.encode('utf-8').decode('unicode_escape', errors='ignore')
                clean_c = re.sub(r'<[^>]+>', '', clean_c)
                clean_c = re.sub(r'\s+', ' ', clean_c).strip()
                if len(clean_c) > 40 and 'http' not in clean_c[:30]:
                    extracted_comments.append(clean_c)
            except Exception:
                pass

        comments_text = ' | '.join([f'Player Note: {c[:250]}' for c in extracted_comments[:3]]) if extracted_comments else 'No player comments recorded.'

        return {
            'name': clean_name,
            'summary': lore_summary,
            'quest_objective': quest_objective or lore_summary,
            'boss_mobs': boss_mobs_text,
            'player_comments': comments_text
        }
    return {'name': f'Unknown {category.capitalize()}'}

print('ZONE 3714:', fetch_wowhead_context('zone', '3714'))
print('QUEST 1643:', fetch_wowhead_context('quest', '1643'))
print('NPC 17977:', fetch_wowhead_context('npc', '17977'))
