import urllib.request

req = urllib.request.Request('http://localhost:3001/repos/demo-corp/user-service', headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode('utf-8', errors='ignore')

print("Has 'name=\"description\"':", 'name="description"' in html)
for part in html.split('><'):
    if 'description' in part:
        print("MATCH:", part[:120])
