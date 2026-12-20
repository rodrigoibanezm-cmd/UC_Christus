import io
import json
import unittest

from uc_christus.mcp_server import Session,serve


class MCPProtocol(unittest.TestCase):
    def test_handshake_and_closed_tools(self):
        calls=[]
        s=Session(lambda name,args:calls.append((name,args)) or {"ok":True})
        def req(method,params=None,id=1):
            return s.handle({"jsonrpc":"2.0","id":id,"method":method,"params":params or {}})
        self.assertIn("error",req("tools/list"))
        self.assertEqual(req("initialize",{"protocolVersion":"2025-06-18"})["result"]["protocolVersion"],"2025-06-18")
        self.assertIsNone(s.handle({"jsonrpc":"2.0","method":"notifications/initialized"}))
        tools=req("tools/list")["result"]["tools"]
        self.assertEqual(len(tools),4)
        self.assertTrue(all(t["annotations"]["readOnlyHint"] and not t["inputSchema"]["additionalProperties"] for t in tools))
        self.assertIn("error",req("tools/call",{"name":"execute_sql","arguments":{"sql":"DELETE"}}))
        self.assertIn("error",req("resources/list"))
        self.assertFalse(req("tools/call",{"name":"list_evaluations"})["result"]["isError"])
        self.assertEqual(calls,[("list_evaluations",{})])

    def test_transport_and_no_exception_payload(self):
        def fail(*args):
            raise RuntimeError("private payload")
        s=Session(fail)
        source=io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}}\n'
            b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
            b'{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_evaluation"}}\n'
            b'{"jsonrpc":"2.0","id":3,"id":4,"method":"ping"}\n')
        sink=io.BytesIO()
        serve(s,source,sink)
        rows=[json.loads(x) for x in sink.getvalue().splitlines()]
        self.assertEqual(len(rows),3)
        self.assertTrue(rows[1]["result"]["isError"])
        self.assertNotIn(b"private payload",sink.getvalue())
        self.assertEqual(rows[2]["error"]["code"],-32700)
