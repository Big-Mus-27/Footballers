"""Fetch public nflverse releases; publish only explicit Sleeper ID matches."""
import csv,gzip,io,json,urllib.request,pathlib,datetime
BASE='https://github.com/nflverse/nflverse-data/releases/download/'
def fetch(path):
    url = BASE + path
    print(f"REQUESTING: {url}", flush=True)
    req = urllib.request.Request(
        url,
        headers={'User-Agent': 'Mozilla/5.0'}
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        print(f"SUCCESS: {r.status}", flush=True)
        return r.read()
with urllib.request.urlopen('https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv',timeout=90) as r: raw=r.read()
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

# Optional datasets: preserve last successful file on retrieval failure.
for year in [season-1,season]:
    try:
        raw=fetch(f'stats_player/stats_player_week_{year}.csv')
        weekly=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
        required={'player_id','week','season','season_type','fantasy_points_ppr'}
        if not weekly or not required.issubset(weekly[0]): raise RuntimeError(f'Unexpected weekly schema: {list(weekly[0]) if weekly else []}')
        fields=('player_id','player_display_name','position','recent_team','team','opponent_team','season','week','season_type','fantasy_points_ppr','targets','receptions','carries','receiving_yards','rushing_yards','passing_yards','passing_tds','rushing_tds','receiving_tds')
        data=[{k:r.get(k,'') for k in fields} for r in weekly if r['season_type']=='REG']
        if not data: raise RuntimeError('No regular season rows')
        (out/f'weekly_{year}.json').write_text(json.dumps({'updated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'rows':data},separators=(',',':'))+'\n')
    except Exception as e:
        print(f'::warning::Weekly stats {year}: {e}')
