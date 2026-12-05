"""Privacy-safe journal correlation. Never exports message text or tool arguments.

Gateway and proxy IDs are independent. Time windows are evidence, not an asserted
one-to-one correlation when concurrent inbound messages exist.
"""
from datetime import datetime
import json
import re


def summarize(gateway_lines, proxy_lines):
    events, traces, tool_starts, tool_durations = [], [], {}, []
    patterns = [('receive',r'\[whatsapp\] Inbound message'),
                ('send_start',r'\[whatsapp\] Sending message'),
                ('send_end',r'\[whatsapp\] Sent message'),
                ('timeout',r'embedded.*(?:timeout|timed out)'),
                ('retry',r'embedded.*retry'),
                ('tool_start',r'embedded.*tool start'),
                ('tool_end',r'embedded.*tool end')]
    for line in gateway_lines:
        stamp = re.match(r'^(\d{4}-\d\d-\d\dT\S+)',line)
        if not stamp:
            continue
        try:
            at = datetime.fromisoformat(stamp[1])
            if at.tzinfo is None:
                continue
        except ValueError:
            continue
        kind = next((name for name,pattern in patterns if re.search(pattern,line,re.I)),None)
        if not kind:
            continue
        event = {'at':at.isoformat(),'event':kind}
        identity = re.search(r'\btoolCallId=([\w-]{1,128})',line)
        if identity and kind=='tool_start':
            tool_starts[identity[1]] = at
        elif identity and kind=='tool_end' and identity[1] in tool_starts:
            ms = (at-tool_starts.pop(identity[1])).total_seconds()*1000
            if ms>=0:
                tool_durations.append(ms)
        events.append(event)
    allowed = {'request_id','received_at','total_ms','tier','reason','model','model_calls',
        'routing_ms','memory_ms','prompt_ms','queue_ms','upstream_ms','send_ms','ttft_ms',
        'model_ttft_ms','prompt_chars','retrieved_sources','load_duration','prompt_eval_duration',
        'prompt_eval_count','prompt_eval_cached_count','eval_duration','eval_count',
        'reasoning_tokens','response_tokens','thinking_chars','tokens_per_second','error'}
    for line in proxy_lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row,dict) or not isinstance(row.get('total_ms'),(int,float)):
            continue
        # Known trace fields only, bounded primitive values; no nested content.
        traces.append({k:v for k,v in row.items() if k in allowed and
                       (v is None or type(v) in (int,float,bool) or isinstance(v,str) and len(v)<=128)})
    receives = [datetime.fromisoformat(e['at']) for e in events if e['event']=='receive']
    sends = [datetime.fromisoformat(e['at']) for e in events if e['event']=='send_end']
    elapsed = (sends[-1]-receives[0]).total_seconds() if len(receives)==1 and sends else None
    return {'events':events,'inference':traces,'single_inbound_to_last_send_seconds':elapsed,
            'completed_tool_calls':len(tool_durations),
            'tool_execution_ms':sum(tool_durations) if tool_durations else None,
            'unclosed_tool_calls':len(tool_starts),'correlation':'time_window_only'}
