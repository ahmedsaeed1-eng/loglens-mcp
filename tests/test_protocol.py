import json,sys,subprocess,unittest
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        async with stdio_client(StdioServerParameters(command=sys.executable,args=["-m","loglens_mcp","serve"])) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                tools=await session.list_tools()
                self.assertEqual([t.name for t in tools.tools],["summarize_build_log"])
                r=await session.call_tool("summarize_build_log",{"log":"FAIL a.js","max_chars":2000})
                self.assertFalse(r.isError,r)
                self.assertEqual(json.loads(r.content[0].text)["coverage"]["error_lines"],1)
                r=await session.call_tool("summarize_build_log",{"log":"FAIL a.js","max_chars":3})
                self.assertTrue(r.isError)
class CLI(unittest.TestCase):
    def test_cli(self):
        r=subprocess.run([sys.executable,"-m","loglens_mcp","summarize"],input=Path("examples/build.json").read_bytes(),capture_output=True,check=True)
        data=json.loads(r.stdout)
        self.assertEqual(data["size"]["output_utf8_bytes"],len(r.stdout))
        r=subprocess.run([sys.executable,"-m","loglens_mcp","summarize"],input=b"{}",capture_output=True)
        self.assertEqual(r.returncode,2)
