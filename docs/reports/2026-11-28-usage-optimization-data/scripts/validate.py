"""Validate generated aggregate CSVs and print compact diagnostics."""
import csv,json
from pathlib import Path
from collections import Counter
out=Path(__file__).resolve().parents[1]/'out'
def read(name):
    with (out/name).open() as f: return list(csv.DictReader(f))
s=json.loads((out/'summary.json').read_text())
print('SUMMARY',json.dumps(s))
for name in ['0-data-quality.csv','5-after-wrap-up.csv','7a-subagents-by-type.csv','9-codex-usage.csv']:
    print(name,json.dumps(read(name),ensure_ascii=False))
for name in ['2-by-project.csv','6-by-skill-command.csv','8a-tool-results.csv']:
    rows=read(name); rows=[r for r in rows if r.get('scope','focus')=='focus']
    print(name,json.dumps(rows[:5],ensure_ascii=False))
rows=read('7c-all-agent-dispatches.csv')
print('JOIN_METHODS',dict(Counter((r['tool'],r['match_method']) for r in rows)))
for name,key,target in [('1-totals-by-month.csv','weighted_units',s['all_weighted_units']),('8a-tool-results.csv','size_bytes',s['focus_tool_result_bytes'])]:
    assert abs(sum(float(r[key]) for r in read(name))-target)<1
for dim in ['position','context','joint']:
    rows=[r for r in read('4-cost-vs-position.csv') if r['dimension']==dim]
    assert sum(int(r['api_calls']) for r in rows)==s['focus_api_calls']
    assert abs(sum(float(r['weighted_units']) for r in rows)-s['focus_weighted_units'])<1
print('VALIDATION_PASS')
