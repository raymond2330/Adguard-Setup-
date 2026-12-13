import argparse, base64, getpass, os, collections, datetime, json, re, sys, urllib.parse, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument('client', help='device IP as shown in the Query Log, e.g. 192.168.1.20')
ap.add_argument('--server', default='http://127.0.0.1')
ap.add_argument('--user', default='admin')
ap.add_argument('--password')
# Password: --password, or --creds <file with a 'Password: ...' line> (default: the file named in
# the ADGUARD_CREDS environment variable); otherwise the script asks for it.
ap.add_argument('--creds', default=os.environ.get('ADGUARD_CREDS'))
a = ap.parse_args()
sys.stdout.reconfigure(encoding='utf-8')

if a.password:
    pw = a.password
elif a.creds:
    pw = re.search(r'^Password:\s+(\S+)', open(a.creds, encoding='utf-8-sig').read(), re.M).group(1)
else:
    pw = getpass.getpass(f'AdGuard Home password for {a.user}: ')
auth = 'Basic ' + base64.b64encode(f'{a.user}:{pw}'.encode()).decode()

# 1. export (the API pages by 'older_than', which must be URL-encoded: it contains '+')
rows, older = [], ''
while True:
    q = {'search': a.client, 'limit': 500}
    if older:
        q['older_than'] = older
    req = urllib.request.Request(f'{a.server}/control/querylog?' + urllib.parse.urlencode(q), headers={'Authorization': auth})
    d = json.load(urllib.request.urlopen(req))
    if not d['data']:
        break
    rows += [r for r in d['data'] if r.get('client') == a.client]
    older = d.get('oldest', '')
    if not older:
        break
if not rows:
    sys.exit(f'No query-log entries for {a.client}.')
rows.sort(key=lambda r: r['time'])

def ts(r):
    return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d*', r'\1', r['time']))

def name(r):
    return r['question']['name'].rstrip('.').lower()

is_block = lambda r: r['reason'] == 'FilteredBlackList' or r['reason'].startswith('FilteredSafeBrowsing')
AD_WORDS = re.compile(r'(^|[.-])(ads?|adx|adserver|ssp\w*|dsp\w*|rtb|bid\w*|track\w*|tracker|pixel|analytics?|telemetry|metrics?|events?|log|logs|sdk\w*|promo|banner|affiliate|mediation)([.-]|\d|$)')

# 2. summary
reasons = collections.Counter(r['reason'] for r in rows)
print(f"Device {a.client}  ({rows[0].get('client_info', {}).get('name') or 'no name'})")
print(f"Period {rows[0]['time'][:19]} .. {rows[-1]['time'][:19]}   queries: {len(rows)}")
for k, v in reasons.most_common():
    print(f"  {k:24} {v:6}  {100 * v / len(rows):5.1f}%")

print('\nTop blocked domains:')
for d, n in collections.Counter(name(r) for r in rows if is_block(r)).most_common(15):
    print(f'  {n:5}  {d}')

# 3. allowed domains with context
allowed, first, cname = collections.Counter(), {}, {}
for r in rows:
    if r['reason'].startswith('Filtered'):
        continue
    d = name(r)
    allowed[d] += 1
    first.setdefault(d, r['time'][11:19])
    cname.setdefault(d, [x['value'].rstrip('.') for x in (r.get('answer') or []) if x.get('type') == 'CNAME'][:1])

print(f'\nAllowed domains ({len(allowed)}), by first-seen time:')
for d in sorted(allowed, key=lambda x: first[x]):
    flag = '  <- check' if AD_WORDS.search(d) else ''
    cn = f"  [CNAME {cname[d][0]}]" if cname[d] else ''
    print(f'  {first[d]}  {allowed[d]:4}  {d}{cn}{flag}')
