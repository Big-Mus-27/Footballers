"""Fetch public nflverse releases; publish only explicit Sleeper ID matches."""
import csv,gzip,io,json,urllib.request,pathlib,datetime
BASE='https://github.com/nflverse/nflverse-data/releases/download/'
def fetch(path):
    with urllib.request.urlopen(BASE+path,timeout=90) as r: return r.read()
with urllib.request.urlopen(
    'https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv',
    timeout=90
) as r:
    raw = r.read()
rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
if not rows or not {'sleeper_id','gsis_id'}.issubset(rows[0]): raise RuntimeError('Unexpected player schema')
ids={}; conflicts=set()
for r in rows:
    sid=r.get('sleeper_id','').strip(); gsis=r.get('gsis_id','').strip()
    if not sid or not gsis: continue
    if sid in ids and ids[sid]['gsis_id']!=gsis: conflicts.add(sid)
    ids[sid]={k:r.get(k,'') for k in ('gsis_id','espn_id','fantasypros_id','display_name','position')}
for sid in conflicts: ids.pop(sid,None)
if not ids: raise RuntimeError('No mapped players')
# Schedule release is independently validated before publishing.
schedule=list(csv.DictReader(io.StringIO(fetch('schedules/games.csv').decode('utf-8-sig'))))
if not schedule or not {'season','week','home_team','away_team'}.issubset(schedule[0]): raise RuntimeError('Unexpected schedule schema')
season=max(int(r['season']) for r in schedule if r['season'].isdigit() and int(r['season'])<=datetime.date.today().year)
games=[{k:r.get(k,'') for k in ('game_id','season','week','game_type','gameday','gametime','home_team','away_team','home_score','away_score')} for r in schedule if r['season']==str(season)]
out=pathlib.Path('data');out.mkdir(exist_ok=True)
for name,obj in [('player_ids',ids),('schedule',games),('status',{'updated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'nflverse','season':season,'mapped_players':len(ids),'conflicts_excluded':len(conflicts),'games':len(games)})]:
    (out/(name+'.json')).write_text(json.dumps(obj,separators=(',',':'))+'\n')
