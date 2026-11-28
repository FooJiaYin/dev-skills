#!/usr/bin/env python3
"""Read-only, line-streamed Claude usage analysis. Run: python3 scripts/analyze.py"""
import csv, json, re, statistics, hashlib
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timezone

ROOT=Path.home()/'.claude/projects'
OUT=Path(__file__).resolve().parents[1]/'out'
OUT.mkdir(exist_ok=True)
FOCUS='2026-11-01'
FIELDS=['input_tokens','cache_creation_input_tokens','cache_read_input_tokens','output_tokens']
WEIGHTS=[1,1.25,.1,5]
KEYWORDS={
 'notion':['notion'], 'browser':['browser','playwright','selenium','瀏覽器'],
 'review':['review','audit','審查','審核'], 'fix':['fix','debug','repair','修復','修正'],
 'test':['test','verify','verification','qa','測試','驗證'],
 'implement':['implement','build','create','實作','開發'],
 'research':['research','investigate','研究','調研'],
 'explore':['explore','search','find','inspect','探索','搜尋']}
calls={}; sessions={}; tools={}; dispatches={}; results={}; links={}
quality=Counter(); codex=Counter(); seen_events=set(); usage_conflicts=set()

def content_text(content):
    if isinstance(content,str): return content
    if isinstance(content,list): return '\n'.join(b.get('text','') for b in content if isinstance(b,dict) and b.get('type')=='text')
    return ''
def encoded(content):
    return (content if isinstance(content,str) else json.dumps(content,ensure_ascii=False,separators=(',',':'))).encode('utf-8')
def kind(prompt):
    for k,words in KEYWORDS.items():
        if any(re.search(r'(?<![a-z])'+re.escape(w)+r'(?![a-z])',prompt.lower()) if w.isascii() else w in prompt for w in words): return k
    return 'other'
def units(tokens): return sum(a*b for a,b in zip(tokens,WEIGHTS))
def focus(t): return t[:10]>=FOCUS
def tool_group(name):
    if name.startswith('mcp__'):
        parts=name.split('__'); return '__'.join(parts[:-1])
    return name
def new_session(p):
    parts=p.relative_to(ROOT).parts
    sub=len(parts)>2
    sid=p.stem; parent=parts[1] if sub else sid
    key=str(p.relative_to(ROOT))
    sessions[key]=dict(project=parts[0],session_id=sid,parent_session_id=parent,is_subagent=sub,first_user_message='',first_prompt='',turns=0,compacted=False,wraps=[],path=key)
    return key,sessions[key]

paths=sorted(ROOT.rglob('*.jsonl'),key=lambda p:(len(p.relative_to(ROOT).parts),str(p)))
quality['files']=len(paths); quality['source_bytes']=sum(p.stat().st_size for p in paths)
for fi,p in enumerate(paths):
    sk,s=new_session(p); active='none'; local_index={}; seen_user=set(); pending_wrap_command=False
    with p.open('r',encoding='utf-8',errors='replace') as f:
        for lineno,line in enumerate(f,1):
            quality['lines']+=1
            try: x=json.loads(line)
            except (ValueError,TypeError): quality['unparsable_lines']+=1; continue
            if not isinstance(x,dict): quality['non_object_lines']+=1; continue
            t=x.get('timestamp') or ''; typ=x.get('type'); m=x.get('message') or {}
            if not isinstance(m,dict): continue
            content=m.get('content',[]); blocks=content if isinstance(content,list) else []
            txt=content_text(content)
            if x.get('isCompactSummary') or x.get('subtype')=='compact_boundary' or 'This session is being continued from a previous conversation' in txt:
                s['compacted']=True
            if typ=='user':
                uid=x.get('uuid') or hashlib.sha256(line.encode()).hexdigest()
                has_result=any(isinstance(b,dict) and b.get('type')=='tool_result' for b in blocks)
                cmds=re.findall(r'<command-name>\s*([^<]+?)\s*</command-name>',txt)
                real=bool(txt.strip()) and not has_result and not x.get('isMeta') and not x.get('isCompactSummary')
                if uid not in seen_user:
                    seen_user.add(uid)
                    if real:
                        pending_wrap_command=False
                        s['turns']+=1
                        if not s['first_prompt']: s['first_prompt']=txt; s['first_user_message']=txt[:80]
                        active='none'
                    if cmds:
                        active=cmds[-1].strip().lstrip('/')
                        for ci,cmd in enumerate(cmds):
                            if 'wrap-up' in cmd:
                                s['wraps'].append((t,uid+str(ci)))
                                pending_wrap_command=True
            if typ=='assistant':
                mid=m.get('id'); usage=m.get('usage')
                # Skill invocations on any split block label the entire response.
                skills=[b.get('input',{}).get('skill','') for b in blocks if isinstance(b,dict) and b.get('type')=='tool_use' and b.get('name')=='Skill']
                if skills: active=skills[-1] or 'none'
                if isinstance(usage,dict):
                    if not mid: quality['usage_without_message_id']+=1
                    else:
                        tokens=[usage.get(k,0) or 0 for k in FIELDS]
                        if mid not in local_index: local_index[mid]=len(local_index)
                        if mid not in calls:
                            calls[mid]=dict(session=sk,t=t,model=m.get('model','unknown'),tokens=tokens,skill=active,index=local_index[mid])
                        else:
                            quality['duplicate_usage_lines']+=1
                            old=calls[mid]
                            if old['tokens']!=tokens: usage_conflicts.add(mid)
                            # Final cumulative snapshot usually has the largest output.
                            if (tokens[3],sum(tokens))>(old['tokens'][3],sum(old['tokens'])): old['tokens']=tokens
                            if old['session']==sk and skills: old['skill']=active
                            if old['session']!=sk: quality['cross_transcript_duplicate_usage_lines']+=1
            for b in blocks:
                if not isinstance(b,dict): continue
                if b.get('type')=='tool_use':
                    tid=b.get('id'); name=b.get('name','unknown'); inp=b.get('input') or {}
                    if not tid or tid in tools: continue
                    tools[tid]=name
                    if name=='Skill' and 'wrap-up' in str(inp.get('skill','')):
                        if pending_wrap_command:
                            quality['command_skill_wrap_pairs_collapsed']+=1
                            pending_wrap_command=False
                        else: s['wraps'].append((t,tid))
                    if name in ('Agent','Task'):
                        prompt=str(inp.get('prompt',''))
                        dispatches[tid]=dict(tool=name,session=sk,t=t,subagent_type=inp.get('subagent_type','unspecified'),model_param=inp.get('model','unspecified'),description=inp.get('description',''),prompt_chars=len(prompt),prompt_bytes=len(prompt.encode()),prompt_kind=kind(prompt),prompt_hash=hashlib.sha256(prompt.strip().encode()).hexdigest(),resume=inp.get('resume',''))
                    if name=='Bash' and focus(t):
                        command=str(inp.get('command','')); matches=[]
                        for pattern in ['codex exec','codex cloud','codex -C','codex review']:
                            if pattern in command: codex[pattern]+=1; matches.append(pattern)
                        if matches: codex['any_matching_command']+=1
                elif b.get('type')=='tool_result':
                    tid=b.get('tool_use_id')
                    if not tid or tid in results: continue
                    raw=b.get('content',''); size=len(encoded(raw))
                    results[tid]=dict(t=t,session=sk,size=size)
                    tr=x.get('toolUseResult')
                    aid=tr.get('agentId') if isinstance(tr,dict) else None
                    if not aid:
                        match=re.search(r'(?:agentId\s*[:=]\s*|/agent-)([a-zA-Z0-9_-]+)',content_text(raw))
                        if match: aid=match.group(1).removesuffix('.jsonl')
                    if aid: links[tid]=str(aid)
    if (fi+1)%200==0: print(f'files={fi+1}/{len(paths)} calls={len(calls)}',flush=True)

quality['conflicting_usage_message_ids']=len(usage_conflicts)
for key in ['unparsable_lines','non_object_lines','usage_without_message_id','command_skill_wrap_pairs_collapsed']:
    quality[key]+=0
quality['main_transcripts']=sum(not s['is_subagent'] for s in sessions.values())
quality['subagent_transcripts']=sum(s['is_subagent'] for s in sessions.values())
for c in calls.values(): c['weighted_units']=units(c['tokens']); c['context']=sum(c['tokens'][:3])
TOTAL=sum(c['weighted_units'] for c in calls.values()); FTOTAL=sum(c['weighted_units'] for c in calls.values() if focus(c['t']))
sections=[]
def emit(name,rows,note,headers=None):
    headers=headers or (list(rows[0]) if rows else ['no_rows'])
    with (OUT/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=headers); w.writeheader(); w.writerows({k:round(v,2) if isinstance(v,float) else v for k,v in row.items()} for row in rows)
    def fmt(v):
        if isinstance(v,float): return f'{v:.2f}'
        return str(v).replace('|','\\|').replace('\n',' ').replace('\r',' ')
    table='| '+' | '.join(headers)+' |\n| '+' | '.join(['---']*len(headers))+' |\n'
    table+='\n'.join('| '+' | '.join(fmt(row.get(h,'')) for h in headers)+' |' for row in rows)
    sections.append(f'## {name}\n\n{note}\n\n{table}\n')
def selected(scope): return [c for c in calls.values() if scope=='all' or focus(c['t'])]
def share(a,b): return 100*a/b if b else 0
def rootkey(s): return (s['project'],s['parent_session_id'])
groups=defaultdict(list)
for c in calls.values(): groups[(c['t'][:7] or 'unknown',c['model'])].append(c)
rows=[]
for (month,model),cs in sorted(groups.items()):
    rows.append(dict(month=month,model=model,sessions=len({rootkey(sessions[c['session']]) for c in cs}),transcripts=len({c['session'] for c in cs}),api_calls=len(cs),**{k:sum(c['tokens'][i] for c in cs) for i,k in enumerate(FIELDS)},weighted_units=sum(c['weighted_units'] for c in cs)))
emit('1-totals-by-month',rows,'All history; UTC timestamp month; sessions are unique project + parent session with calls, including child-only activity; model rows are not additive for session counts.')
emit('1b-token-categories',[dict(scope=scope,category=category,raw_tokens=sum(c['tokens'][i] for c in selected(scope)),weighted_units=sum(c['tokens'][i] for c in selected(scope))*WEIGHTS[i],share_pct=share(sum(c['tokens'][i] for c in selected(scope))*WEIGHTS[i],TOTAL if scope=='all' else FTOTAL)) for scope in ['all','focus'] for i,category in enumerate(FIELDS)],'Raw tokens and weighted contribution by category; share denominator is total weighted units for the selected scope.')
project_rows=[]; session_rows=[]; skill_rows=[]; wrap_rows=[]
rootwrap={}
for s in sessions.values():
    if not s['is_subagent'] and s['wraps']: rootwrap[rootkey(s)]=min(t for t,_ in s['wraps'])
for scope in ['all','focus']:
    cs=selected(scope); total=sum(c['weighted_units'] for c in cs); pg=defaultdict(list); sg=defaultdict(list); kg=defaultdict(list)
    for c in cs:
        pg[sessions[c['session']]['project']].append(c); sg[c['session']].append(c); kg[c['skill']].append(c)
    for project,pc in sorted(pg.items(),key=lambda kv:-sum(c['weighted_units'] for c in kv[1]))[:20]:
        w=sum(c['weighted_units'] for c in pc)
        project_rows.append(dict(scope=scope,project=project,weighted_units=w,share_pct=share(w,total),sessions=len({rootkey(sessions[c['session']]) for c in pc})))
    for sk,sc in sorted(sg.items(),key=lambda kv:-sum(c['weighted_units'] for c in kv[1]))[:30]:
        s=sessions[sk]
        session_rows.append(dict(scope=scope,project=s['project'],session_id=s['session_id'],is_subagent=s['is_subagent'],parent_session_id=s['parent_session_id'],first_user_message=s['first_user_message'],turns=s['turns'],api_calls=len(sc),peak_context=max(c['context'] for c in sc),weighted_units=sum(c['weighted_units'] for c in sc),compacted=s['compacted']))
    for skill,kc in sorted(kg.items(),key=lambda kv:-sum(c['weighted_units'] for c in kv[1])):
        w=sum(c['weighted_units'] for c in kc)
        skill_rows.append(dict(scope=scope,skill=skill,weighted_units=w,api_calls=len(kc),share_pct=share(w,total)))
    after=0; direct=0
    for c in cs:
        s=sessions[c['session']]; own=min((t for t,_ in s['wraps']),default='9999'); parent=rootwrap.get(rootkey(s),'9999')
        if c['t']>own: direct+=c['weighted_units']
        if c['t']>min(own,parent): after+=c['weighted_units']
    active_roots={rootkey(sessions[c['session']]) for c in cs}
    eligible=[s for s in sessions.values() if not s['is_subagent'] and rootkey(s) in active_roots]
    wrap_rows.append(dict(scope=scope,weighted_units=total,after_wrap_including_children=after,share_pct=share(after,total),after_own_transcript_wrap=direct,own_share_pct=share(direct,total),sessions=len(active_roots),sessions_with_wrap=sum(bool(s['wraps']) for s in eligible),sessions_with_2plus_wraps=sum(len(s['wraps'])>=2 for s in eligible),subagent_transcripts_with_2plus_wraps=sum(len(sessions[sk]['wraps'])>=2 for sk in sg if sessions[sk]['is_subagent'])))
emit('2-by-project',project_rows,'Top 20 independently for all history and focus; includes subagent usage; share denominator is all usage in that scope.')
emit('3-top-sessions',session_rows,'Top 30 transcripts per scope; subagents separately tagged and linked; cost/peak/calls use selected period, turns and compaction use entire transcript; turns exclude tool-result-only, isMeta and compact-summary records.')
position=lambda i:'0–39' if i<40 else '40–79' if i<80 else '80–159' if i<160 else '160–239' if i<240 else '240+'
context=lambda n:'<100k' if n<100000 else '100–200k' if n<200000 else '200–400k' if n<400000 else '400–700k' if n<700000 else '700k+'
bg=defaultdict(list)
for c in selected('focus'):
    p=position(c['index']); q=context(c['context'])
    for key in [('position',p,'all'),('context','all',q),('joint',p,q)]: bg[key].append(c['weighted_units'])
emit('4-cost-vs-position',[dict(dimension=k[0],call_index=k[1],context_size=k[2],api_calls=len(v),median_weighted_units=statistics.median(v),mean_weighted_units=statistics.mean(v),weighted_units=sum(v),share_pct=share(sum(v),FTOTAL)) for k,v in sorted(bg.items())],'Focus only; zero-based call index over full transcript, reset for each subagent; context = input + both cache categories; upper bounds exclusive; marginal and joint rows are separate distributions.')
emit('5-after-wrap-up',wrap_rows,'Strictly later than first marker timestamp; inherited parent wrap includes child costs; own-transcript column excludes inheritance; a wrap command and its first subsequent wrap Skill before the next real user message count once; focus session counts use active roots and lifetime markers.')
emit('6-by-skill-command',skill_rows,'Most recent Skill input.skill or user command-name, cleared by next non-meta textual user message; tool results do not clear; Skill-invoking response itself attributed to that skill; subagents start independently at none.')

agent_lookup=defaultdict(list); prompt_lookup=defaultdict(list); subcost=defaultdict(float); subcalls=Counter()
for c in selected('focus'):
    subcost[c['session']]+=c['weighted_units']; subcalls[c['session']]+=1
for sk,s in sessions.items():
    if s['is_subagent']:
        agent_lookup[(s['project'],s['parent_session_id'],s['session_id'].removeprefix('agent-'))].append(sk)
        prompt_lookup[(s['project'],s['parent_session_id'],hashlib.sha256(s['first_prompt'].strip().encode()).hexdigest())].append(sk)
matched=set(); dispatch_rows=[]
for tid,d in dispatches.items():
    if not focus(d['t']): continue
    s=sessions[d['session']]; base=(s['project'],s['parent_session_id']); candidates=agent_lookup.get((*base,links.get(tid,'')),[]); method='result_agent_id'
    if not candidates and d['resume']: candidates=agent_lookup.get((*base,str(d['resume'])),[]); method='resume_id'
    if not candidates: candidates=prompt_lookup.get((*base,d['prompt_hash']),[]); method='exact_prompt'
    target=candidates[0] if len(candidates)==1 else None
    repeated=bool(target and target in matched)
    if target: matched.add(target)
    row=dict(tool=d['tool'],project=s['project'],parent_session_id=s['parent_session_id'],dispatch_id=tid,subagent_type=d['subagent_type'],model_param=d['model_param'],description=d['description'],prompt_chars=d['prompt_chars'],prompt_bytes=d['prompt_bytes'],prompt_kind=d['prompt_kind'],subagent_transcript=target or '',match_method=method if target else 'unmatched',repeated_transcript=repeated,weighted_units=subcost[target] if target and not repeated else '',api_calls=subcalls[target] if target and not repeated else '')
    dispatch_rows.append(row)
agent_rows=[r for r in dispatch_rows if r['tool']=='Agent']; ag=defaultdict(list)
for r in agent_rows: ag[r['subagent_type']].append(r)
emit('7a-subagents-by-type',[dict(subagent_type=k,dispatches=len(v),matched=sum(bool(r['subagent_transcript']) for r in v),unmatched=sum(not r['subagent_transcript'] for r in v),prompt_chars=sum(r['prompt_chars'] for r in v),weighted_units=sum(r['weighted_units'] or 0 for r in v)) for k,v in sorted(ag.items(),key=lambda kv:-sum(r['weighted_units'] or 0 for r in kv[1]))],'Focus Agent invocations only; joins by result agentId, resume ID, then unique exact prompt within parent; transcript focus cost allocated once, earliest encountered dispatch; repeated/resumed dispatch incremental cost cannot be isolated.')
emit('7b-top-agent-dispatches',sorted(agent_rows,key=lambda r:-(r['weighted_units'] or 0))[:40],'Top 40 Agent dispatches by matched own transcript cost; blank cost means unmatched or already allocated, not zero.')
emit('7c-all-agent-dispatches',dispatch_rows,'Every focus Agent dispatch plus legacy Task dispatches (tool column); prompt_kind first-match precedence and keywords: '+json.dumps(KEYWORDS,ensure_ascii=False)+'; ASCII keywords use word boundaries; unmatched defaults to other.')
quality['focus_agent_dispatches']=len(agent_rows); quality['focus_legacy_task_dispatches']=len(dispatch_rows)-len(agent_rows)
quality['unmatched_focus_agent_dispatches']=sum(not r['subagent_transcript'] for r in agent_rows)
quality['unmatched_focus_subagent_transcripts']=sum(s['is_subagent'] and subcalls[sk]>0 and sk not in matched for sk,s in sessions.items())
rg=defaultdict(list); rr=[]
for tid,r in results.items():
    if not focus(r['t']): continue
    name=tools.get(tid,'unknown'); group=tool_group(name); rg[group].append(r['size'])
    rr.append(dict(tool=name,project=sessions[r['session']]['project'],session_id=sessions[r['session']]['session_id'],tool_use_id=tid,size_bytes=r['size']))
rt=sum(r['size_bytes'] for r in rr)
emit('8a-tool-results',[dict(tool=k,results=len(v),size_bytes=sum(v),share_pct=share(sum(v),rt)) for k,v in sorted(rg.items(),key=lambda kv:-sum(kv[1]))],'Focus tool_result timestamp; distinct tool_use_id, first result retained; UTF-8 bytes for strings, compact ensure_ascii=False JSON bytes for structured content; MCP grouped by prefix before final __; bytes are not tokens.')
emit('8b-largest-tool-results',sorted(rr,key=lambda r:-r['size_bytes'])[:20],'Top 20 focus single tool_result content sizes; full tool name retained.')
emit('9-codex-usage',[dict(pattern=k,bash_commands=codex[k]) for k in ['codex exec','codex cloud','codex -C','codex review','any_matching_command']],'Focus distinct Bash tool_use IDs; literal substring match in command, including quoted/documentation strings; categories can overlap; counts invocation text, not successful execution.')
emit('0-data-quality',[dict(metric=k,value=v) for k,v in sorted(quality.items())],'Files discovered recursively; data read only; malformed JSON skipped; message.id globally deduplicated; first encountered transcript owns copied calls (main files first, then lexicographic path), affecting project/session attribution; conflicting usage snapshots select greatest output_tokens then greatest raw total; no estimation for missing usage; source files may change while reading.')
inventory=[]
for sk,s in sessions.items():
    inventory.append({k:v for k,v in s.items() if k not in ['first_prompt','wraps']}|{'wrap_markers':len(s['wraps']),'focus_weighted_units':subcost[sk]})
with (OUT/'session-inventory.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(inventory[0]));w.writeheader();w.writerows(inventory)
summary=dict(all_api_calls=len(calls),all_weighted_units=TOTAL,focus_api_calls=sum(focus(c['t']) for c in calls.values()),focus_weighted_units=FTOTAL,focus_raw_tokens={k:sum(c['tokens'][i] for c in selected('focus')) for i,k in enumerate(FIELDS)},focus_subagent_weighted_units=sum(c['weighted_units'] for c in selected('focus') if sessions[c['session']]['is_subagent']),focus_tool_result_bytes=rt)
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
(OUT/'RESULTS.md').write_text('# Claude Code usage data\n\nGenerated UTC: '+datetime.now(timezone.utc).isoformat()+'\n\nFocus: timestamps >= 2026-11-01 (UTC), no upper cutoff. Weighted units = input × 1 + cache creation × 1.25 + cache read × 0.1 + output × 5. Proxy units are not billing or weekly-limit percentages. All tables include main and subagent API usage unless explicitly scoped.\n\n'+ '\n'.join(sections))
assert abs(sum(r['weighted_units'] for r in rows)-TOTAL)<max(1,TOTAL*1e-12)
assert abs(sum(r['weighted_units'] for r in skill_rows if r['scope']=='focus')-FTOTAL)<max(1,FTOTAL*1e-12)
print(json.dumps(summary,indent=2),flush=True)
