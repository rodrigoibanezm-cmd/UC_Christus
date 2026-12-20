"""Interoperability with the independent official MCP Python SDK client."""
import asyncio
import json
import os
import sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    env={**os.environ,"UC_MCP_DSN":"host=localhost dbname=uc_test user=uc_mcp_ci password=local_mcp_test_only"}
    server=StdioServerParameters(command=sys.executable,args=["-m","uc_christus.mcp_server"],env=env)
    async with stdio_client(server) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            tools=await session.list_tools()
            assert len(tools.tools)==4
            result=await session.call_tool("list_evaluations",{"limit":1})
            assert not result.isError
            data=json.loads(result.content[0].text)["data"]
            assert len(data["evaluations"])==1
            print("Official MCP SDK client: handshake, tools/list and tools/call passed")

if __name__=="__main__":
    asyncio.run(main())
