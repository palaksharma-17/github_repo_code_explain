import json

with open('lighthouse-mobile-repo.json', 'r', encoding='utf-8') as f:
    report = json.load(f)

audits = report.get('audits', {})

print('=== SEO AUDITS < 1 ===')
for a in report['categories']['seo']['auditRefs']:
    audit_id = a['id']
    audit_obj = audits.get(audit_id, {})
    if audit_obj.get('score', 0) is not None and audit_obj.get('score', 0) < 1:
        print(f"{audit_id}: {audit_obj.get('title')} | {audit_obj.get('explanation') or audit_obj.get('displayValue')}")

print('\n=== ACCESSIBILITY AUDITS < 1 ===')
for a in report['categories']['accessibility']['auditRefs']:
    audit_id = a['id']
    audit_obj = audits.get(audit_id, {})
    if audit_obj.get('score', 0) is not None and audit_obj.get('score', 0) < 1:
        print(f"{audit_id}: {audit_obj.get('title')}")
        for item in audit_obj.get('details', {}).get('items', []):
            print("   Selector:", item.get('node', {}).get('selector'))
            print("   Snippet:", item.get('node', {}).get('snippet'))
            print("   Explanation:", item.get('explanation'))

print('\n=== CLS ELEMENTS ===')
cls_details = audits.get('layout-shift-elements', {}).get('details', {})
for item in cls_details.get('items', []):
    print("Shifted Node:", item.get('node', {}).get('snippet'), "Score:", item.get('score'))
