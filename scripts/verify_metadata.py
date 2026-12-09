import urllib.request
import re
import sys

pages = [
    ('/', 'Code Explainer', 'https://codeexplainer.dev/'),
    ('/repos', 'Repository Directory', 'https://codeexplainer.dev/repos'),
    ('/repos/demo-corp/user-service', 'demo-corp/user-service', 'https://codeexplainer.dev/repos/demo-corp/user-service'),
    ('/privacy', 'Privacy Policy', 'https://codeexplainer.dev/privacy'),
    ('/terms', 'Terms and Conditions', 'https://codeexplainer.dev/terms'),
]

print('=== VERIFYING HTML METADATA TAGS ===')
all_passed = True

for path, expected_title_part, expected_canonical in pages:
    url = 'http://localhost:3000' + path
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp:
        html = resp.read().decode('utf-8', errors='ignore')
    
    print(f'\n--- Checking Page: {path} ---')
    # 1. Title
    title_m = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
    title = title_m.group(1) if title_m else 'MISSING'
    has_title = expected_title_part in title
    print(f'Title: "{title}" -> {"PASS" if has_title else "FAIL"}')
    if not has_title:
        all_passed = False

    # 2. Description
    desc_m = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
    desc = desc_m.group(1) if desc_m else 'MISSING'
    print(f'Description: "{desc[:45]}..." -> {"PASS" if desc != "MISSING" else "FAIL"}')
    if desc == 'MISSING':
        all_passed = False

    # 3. Canonical
    canon_m = re.search(r'<link\s+rel=["\']canonical["\']\s+href=["\'](.*?)["\']', html, re.IGNORECASE)
    canon = canon_m.group(1) if canon_m else 'MISSING'
    # Base or path match
    canon_ok = expected_canonical.rstrip('/') in canon
    print(f'Canonical: "{canon}" (expected "{expected_canonical}") -> {"PASS" if canon_ok else "FAIL"}')
    if not canon_ok:
        all_passed = False

    # 4. Generator check
    gen_m = re.search(r'<meta\s+name=["\']generator["\']', html, re.IGNORECASE)
    print(f'No Generator tag: {"PASS (None found)" if not gen_m else "FAIL (Found generator tag)"}')
    if gen_m:
        all_passed = False

    # 5. Icons check
    has_icon = bool(re.search(r'<link\s+[^>]*rel=["\']icon["\']', html, re.IGNORECASE))
    has_apple = bool(re.search(r'<link\s+[^>]*rel=["\']apple-touch-icon["\']', html, re.IGNORECASE))
    print(f'Icon links: icon={has_icon}, apple-touch-icon={has_apple} -> {"PASS" if (has_icon and has_apple) else "FAIL"}')
    if not (has_icon and has_apple):
        all_passed = False

print('\n====================================')
if all_passed:
    print('OVERALL RESULT: ALL METADATA CHECKS PASSED!')
else:
    print('OVERALL RESULT: SOME CHECKS FAILED')
    sys.exit(1)
