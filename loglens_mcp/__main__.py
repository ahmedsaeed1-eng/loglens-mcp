import argparse
import json
import sys
from .core import summarize,serialize,MAX_INPUT_BYTES

def serve():
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("LogLens",instructions="Classify explicitly supplied benign compile and test logs. Never retrieve logs, run commands, infer security findings, or verify outcomes independently.")
    @mcp.tool()
    def summarize_build_log(log: str,complete: bool=False,max_chars: int=16000)->str:
        """Return bounded compact JSON, preserving line counts, excerpts and omitted evidence."""
        return serialize(summarize(log,complete,max_chars))
    mcp.run(transport="stdio")

def main():
    parser=argparse.ArgumentParser(description="Offline build/test log summaries")
    parser.add_argument("action",choices=["summarize","serve"])
    args=parser.parse_args()
    if args.action=="serve": serve(); return 0
    try:
        raw=sys.stdin.buffer.read(MAX_INPUT_BYTES*6+1)
        if len(raw)>MAX_INPUT_BYTES*6: raise ValueError("JSON input too large")
        data=json.loads(raw)
        if not isinstance(data,dict) or set(data)-{"log","complete","max_chars"}: raise ValueError("Expected log, optional complete and max_chars")
        result=summarize(**data)
        sys.stdout.buffer.write(serialize(result).encode("utf-8"))
        return 0
    except (TypeError,ValueError,UnicodeError) as e:
        print(f"Error: {e}",file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())
