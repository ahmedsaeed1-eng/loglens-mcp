"""Bounded summaries of caller-supplied build and test logs. No retrieval."""
import json
import re
import hashlib

MAX_INPUT_BYTES=262144
MAX_LINES=10000
MAX_EXCERPT=220
MAX_LINE_NUMBERS=12
PATTERNS=[
    ("typescript",re.compile(r"^(?P<location>.+?\(\d+,\d+\)):\s*(?P<severity>error|warning)\s+(?P<code>TS\d+):\s*(?P<message>.*)$")),
    ("typescript",re.compile(r"^(?P<location>.+?:\d+:\d+)\s+-\s+(?P<severity>error|warning)\s+(?P<code>TS\d+):\s*(?P<message>.*)$")),
    ("dart",re.compile(r"^\s*(?P<severity>error|warning|info)\s*[•-]\s*(?P<message>.*?)\s*[•-]\s*(?P<location>.+?:\d+:\d+)\s*[•-]\s*(?P<code>[a-z_]+)\s*$")),
    ("dart",re.compile(r"^(?P<location>.+?:\d+:\d+):\s*(?P<severity>Error|Warning):\s*(?P<message>.*)$")),
    ("gradle",re.compile(r"^> Task (?P<location>:[\w:.-]+) (?P<severity>FAILED)\s*$")),
    ("gradle",re.compile(r"^(?P<severity>e|w):\s*(?P<location>.+?:\d+:\d+):?\s*(?P<message>.+)$")),
    ("pytest",re.compile(r"^(?P<severity>FAILED|ERROR)\s+(?P<location>[^\s]+)(?:\s+-\s+(?P<message>.*))?$")),
    ("jest-vitest",re.compile(r"^\s*(?P<severity>FAIL)\s+(?P<location>[^\s]+)(?:\s+(?P<message>.*))?$")),
    ("rust",re.compile(r"^(?P<severity>error|warning)(?:\[(?P<code>E\d{4})\])?:\s+(?P<message>.+)$")),
    ("go",re.compile(r"^--- (?P<severity>FAIL):\s+(?P<location>Test\S+|Example\S+|Benchmark\S+|Fuzz\S+)(?:\s+\(\d+(?:\.\d+)?s\))?\s*$")),
]
ANSI=re.compile(r"\x1b\[[0-9;]*m")
CONTROL=re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
SUMMARY=re.compile(r"^\s*(?:=+\s*(?:\d+\s+(?:passed|failed|errors?|skipped|warnings?)\b[^=]*)=+|(?:Test Suites|Tests|Snapshots|Time):\s+.+|BUILD (?:SUCCESSFUL|FAILED)(?: in .*)?|(?:✓|✔)\s+.*)$")
FAIL_SUMMARY=re.compile(r"\b(?:[1-9]\d*\s+(?:failed|errors?|warnings?)|BUILD FAILED)\b",re.I)
PASS_SUMMARY=re.compile(r"\b(?:[1-9]\d*\s+passed|BUILD SUCCESSFUL)\b",re.I)

def safe_text(line):
    return CONTROL.sub(lambda m:f"\\x{ord(m.group()):02x}",ANSI.sub("",line))

def clipped(value):
    return value[:MAX_EXCERPT]+("…" if len(value)>MAX_EXCERPT else "")

def serialize(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def classify(raw):
    line=safe_text(raw)
    for family,pattern in PATTERNS:
        m=pattern.fullmatch(line)
        if not m: continue
        d=m.groupdict()
        severity=d.get("severity","").lower()
        severity="error" if severity in ("e","error","failed","fail") else "warning" if severity in ("w","warning") else "info"
        return family,severity,d.get("location","") or "",d.get("code","") or "",d.get("message","") or "",line
    return None

def summarize(log,complete=False,max_chars=16000):
    if not isinstance(log,str): raise ValueError("log must be text")
    if type(complete) is not bool: raise ValueError("complete must be a boolean")
    if type(max_chars) is not int or not 1000<=max_chars<=100000: raise ValueError("max_chars must be 1000–100000")
    try: raw_bytes=len(log.encode("utf-8"))
    except UnicodeError: raise ValueError("Invalid UTF-8 text") from None
    if raw_bytes>MAX_INPUT_BYTES: raise ValueError("Input exceeds 256 KiB; supply a smaller labeled excerpt")
    lines=log.splitlines()
    if len(lines)>MAX_LINES: raise ValueError("Input exceeds 10,000 lines")
    groups={}
    unknown=[]
    summaries=[]
    blank=0
    recognized=0
    unknown_count=0
    summary_count=0
    error_count=0
    warning_count=0
    fail_summary=False
    pass_summary=False
    clipped_count=0
    for n,raw in enumerate(lines,1):
        line=safe_text(raw)
        if not line.strip():
            blank+=1; continue
        hit=classify(raw)
        if hit:
            recognized+=1
            family,severity,location,code,message,display=hit
            if severity=="error": error_count+=1
            elif severity=="warning": warning_count+=1
            # Group exact raw lines, not inferred root causes.
            key=(family,severity,raw)
            if key not in groups:
                groups[key]={"family":family,"severity":severity,"location":clipped(location),"code":clipped(code),"message":clipped(message),"excerpt":clipped(display),"count":0,"lines":[],"omitted_line_numbers":0,"raw_sha256":hashlib.sha256(raw.encode("utf-8")).hexdigest(),"excerpt_truncated":any(len(v)>MAX_EXCERPT for v in (location,code,message,display))}
            item=groups[key]; item["count"]+=1
            if len(item["lines"])<MAX_LINE_NUMBERS: item["lines"].append(n)
            else: item["omitted_line_numbers"]+=1
        elif SUMMARY.fullmatch(line):
            summary_count+=1
            fail_summary |= bool(FAIL_SUMMARY.search(line))
            pass_summary |= bool(PASS_SUMMARY.search(line))
            summaries.append({"line":n,"excerpt":clipped(line),"excerpt_truncated":len(line)>MAX_EXCERPT})
        else:
            unknown_count+=1
            unknown.append({"line":n,"excerpt":clipped(line),"excerpt_truncated":len(line)>MAX_EXCERPT})
        if len(line)>MAX_EXCERPT: clipped_count+=1
    result={"status":"incomplete","complete_claim":complete,"coverage":{"input_lines":len(lines),"diagnostic_lines":recognized,"unknown_lines":unknown_count,"summary_lines":summary_count,"blank_lines":blank,"error_lines":error_count,"warning_lines":warning_count,"input_excerpt_truncations":clipped_count},
            "diagnostics":[],"unknown":[],"summaries":[],
            "omitted":{"diagnostic_groups":len(groups),"diagnostic_lines":recognized,"unknown_lines":unknown_count,"summary_lines":summary_count,"line_numbers":0},
            "size":{"input_chars":len(log),"input_utf8_bytes":raw_bytes,"output_chars":0,"output_utf8_bytes":0,"char_reduction":0,"byte_reduction":0},
            "note":"Only supplied lines classified; no execution or independent build verification. Unknown excerpts may contain failures."}
    def metrics():
        # Recalculate self-referential serialized length to a fixed point.
        for _ in range(15):
            serialized=serialize(result); c=len(serialized); b=len(serialized.encode("utf-8"))
            value={"input_chars":len(log),"input_utf8_bytes":raw_bytes,"output_chars":c,"output_utf8_bytes":b,"char_reduction":len(log)-c,"byte_reduction":raw_bytes-b}
            if result["size"]==value: return
            result["size"]=value
    def status():
        omitted=result["omitted"]
        incomplete=(not complete or unknown_count or clipped_count or any(omitted.values()))
        result["status"]="diagnostics_detected" if error_count or warning_count or fail_summary else "incomplete" if incomplete or not pass_summary else "no_recognized_diagnostics"
        result["coverage"]["incomplete"]=bool(incomplete or not pass_summary)
    status(); metrics()
    if len(serialize(result))>max_chars: raise ValueError("Budget too small for coverage metadata")
    rank={"error":0,"warning":1,"info":2}
    categories=[("diagnostics",sorted(groups.values(),key=lambda x:(rank[x["severity"]],x["lines"][0])),"diagnostic_groups"),("summaries",summaries,"summary_lines"),("unknown",unknown,"unknown_lines")]
    for name,items,omission in categories:
        for item in items:
            result[name].append(item)
            result["omitted"][omission]-=1
            if name=="diagnostics":
                result["omitted"]["diagnostic_lines"]-=item["count"]
                result["omitted"]["line_numbers"]+=item["omitted_line_numbers"]
            status(); metrics()
            if len(serialize(result))>max_chars:
                result[name].pop()
                result["omitted"][omission]+=1
                if name=="diagnostics":
                    result["omitted"]["diagnostic_lines"]+=item["count"]
                    result["omitted"]["line_numbers"]-=item["omitted_line_numbers"]
                status(); metrics()
                # Keep remaining entries explicitly omitted, not silently dropped.
                break
    status(); metrics()
    if len(serialize(result))>max_chars: raise ValueError("Budget cannot contain coverage metadata")
    return result
