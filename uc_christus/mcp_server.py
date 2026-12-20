"""Local MCP stdio server (JSON-RPC 2.0, newline-delimited UTF-8).
No network listener, dynamic SQL, model, resources, prompts or write tools."""
import json
import os
import sys
from datetime import date,datetime
from decimal import Decimal
from uuid import UUID

from .auditor import AuditContext,AuditError,VERSION,query

PROTOCOLS=("2025-06-18","2025-03-26","2024-11-05")
MAX_LINE=65536
MAX_OUTPUT=1_000_000
UUID_SCHEMA={"type":"string","format":"uuid"}
DATE_SCHEMA={"type":"string","format":"date"}
LIMIT={"type":"integer","minimum":1,"maximum":100}
CURSOR={"type":"integer","minimum":0,"maximum":2**63-1}


def _tool(name,description,properties,required=()):
    return {"name":name,"description":description,
            "inputSchema":{"type":"object","properties":properties,"required":list(required),"additionalProperties":False},
            "annotations":{"readOnlyHint":True,"destructiveHint":False,"openWorldHint":False}}


TOOLS=[
    _tool("get_evaluation","Persisted P1 facts, safe literal evidence, P2 criteria and human decisions.",
          {"evaluation_id":UUID_SCHEMA},("evaluation_id",)),
    _tool("get_run_trace","P3 ordered events and access history, including runs without evaluations.",
          {"run_id":UUID_SCHEMA,"after_sequence":CURSOR,"after_access_id":CURSOR,"access_through_id":CURSOR,"limit":LIMIT},("run_id",)),
    _tool("list_evaluations","Paginated EST-01 evaluations in the authorized tenant.",
          {"study_version_id":UUID_SCHEMA,"result":{"type":"string","enum":["candidato","no_candidato","revisar"]},
           "cursor":UUID_SCHEMA,"limit":LIMIT}),
    _tool("get_quality_summary","SQL counts, missing facts and known inference costs, not clinical accuracy. UTC dates; to_date exclusive.",
          {"study_version_id":UUID_SCHEMA,"from_date":DATE_SCHEMA,"to_date":DATE_SCHEMA}),
]


def _json_default(v):
    if isinstance(v,(UUID,date,datetime,Decimal)):
        return str(v)
    raise TypeError("unsupported_value")


def _encode(value):
    return json.dumps(value,default=_json_default,ensure_ascii=False,allow_nan=False,separators=(",",":"))


def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate_key")
        result[k]=v
    return result


class Session:
    def __init__(self,execute):
        self.execute=execute
        self.state="new"

    def handle(self,request):
        if (type(request) is not dict or request.get("jsonrpc")!="2.0"
                or type(request.get("method")) is not str
                or ("id" in request and type(request["id"]) not in (str,int))):
            return self.error(None,-32600,"Invalid request")
        rid=request.get("id")
        method=request["method"]
        params=request.get("params",{})
        if rid is None:
            if method=="notifications/initialized" and self.state=="initializing":
                self.state="ready"
            return None
        if type(params) is not dict:
            return self.error(rid,-32602,"Invalid params")
        if method=="initialize" and self.state=="new":
            version=params.get("protocolVersion")
            if type(version) is not str:
                return self.error(rid,-32602,"Invalid params")
            self.state="initializing"
            result={"protocolVersion":version if version in PROTOCOLS else PROTOCOLS[0],
                    "capabilities":{"tools":{"listChanged":False}},
                    "serverInfo":{"name":"uc-christus-auditor","version":VERSION}}
        elif method=="ping":
            result={}
        elif self.state!="ready":
            return self.error(rid,-32002,"Server not initialized")
        elif method=="tools/list":
            if params:
                return self.error(rid,-32602,"Invalid params")
            result={"tools":TOOLS}
        elif method=="tools/call":
            if set(params)-{"name","arguments","_meta"} or params.get("name") not in [t["name"] for t in TOOLS] or type(params.get("arguments",{})) is not dict:
                return self.error(rid,-32602,"Invalid tool or arguments")
            try:
                payload=_encode(self.execute(params["name"],params.get("arguments",{})))
                if len(payload.encode("utf-8"))>MAX_OUTPUT//2:
                    raise AuditError("response_limit")
                result={"content":[{"type":"text","text":payload}],"isError":False}
            except Exception:
                result={"content":[{"type":"text","text":"query_denied_or_failed"}],"isError":True}
        else:
            return self.error(rid,-32601,"Method not found")
        return {"jsonrpc":"2.0","id":rid,"result":result}

    @staticmethod
    def error(rid,code,message):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":code,"message":message}}


def serve(session,source,sink):
    while True:
        line=source.readline(MAX_LINE+1)
        if not line:
            return
        if len(line)>MAX_LINE:
            # Stop instead of processing a truncated or unbounded request.
            return
        try:
            request=json.loads(line,object_pairs_hook=_unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            response=session.handle(request)
        except Exception:
            response=session.error(None,-32700,"Parse error")
        if response is not None:
            encoded=_encode(response).encode("utf-8")
            if len(encoded)>MAX_OUTPUT:
                encoded=_encode(session.error(response.get("id"),-32000,"Response limit")).encode("utf-8")
            sink.write(encoded+b"\n")
            sink.flush()


def main():
    import psycopg
    try:
        # Operator config, never tool arguments. Dedicated DB login only;
        # no administrator or runtime role accepted by the launcher.
        with psycopg.connect(os.environ["UC_MCP_DSN"],autocommit=True,connect_timeout=5) as conn:
            row=conn.execute("""SELECT NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb
                AND NOT pg_has_role(session_user,'uc_runtime','MEMBER')
                AND NOT pg_has_role(session_user,'uc_security','MEMBER')
                AND pg_has_role(session_user,'uc_auditor','MEMBER')
                FROM pg_roles WHERE rolname=session_user""").fetchone()
            if not row or not row[0]:
                raise AuditError("dedicated_auditor_login_required")
            conn.execute("SET ROLE uc_auditor")
            identity=conn.execute("SELECT * FROM uc.authenticated_identity()").fetchone()
            if not identity or identity[2]!="auditor":
                raise AuditError("login_not_bound")
            ctx=AuditContext(identity[0],identity[1])
            serve(Session(lambda name,args:query(conn,ctx,name,args)),sys.stdin.buffer,sys.stdout.buffer)
    except Exception:
        # Never print DSN, payload, SQL error or clinical data.
        sys.stderr.write("MCP startup or transport failed\n")
        return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
