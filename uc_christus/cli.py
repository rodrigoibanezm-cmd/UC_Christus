"""Local authenticated clinical CLI. No arbitrary SQL or identity arguments."""
import argparse
import json
import os
from pathlib import Path
from uuid import UUID,uuid4

import psycopg

from .access import authenticated_context
from .communication import list_alerts,detail,review_evaluation,act


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="operation",required=True)
    sub.add_parser("alerts")
    for name in ("detail","review"):
        s=sub.add_parser(name)
        s.add_argument("id",type=UUID)
    s=sub.add_parser("action")
    s.add_argument("id",type=UUID)
    s.add_argument("event",choices=("visto","acepto_evaluar","descartado"))
    s.add_argument("--request-id",type=UUID,default=None)
    args=p.parse_args()
    try:
        with psycopg.connect(os.environ["UC_CLINICAL_DSN"],autocommit=True,connect_timeout=5) as conn:
            valid=conn.execute("""SELECT NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb
                AND pg_has_role(session_user,'uc_runtime','MEMBER')
                AND NOT pg_has_role(session_user,'uc_auditor','MEMBER')
                AND NOT pg_has_role(session_user,'uc_security','MEMBER')
                FROM pg_roles WHERE rolname=session_user""").fetchone()
            if not valid or not valid[0]:
                raise ValueError("dedicated_login_required")
            conn.execute("SET ROLE uc_runtime")
            ctx=authenticated_context(conn,getattr(args,"request_id",None) or uuid4())
            if args.operation=="alerts":
                result=list_alerts(conn,ctx)
            elif args.operation=="detail":
                result=detail(conn,ctx,args.id)
            elif args.operation=="review":
                result=review_evaluation(conn,ctx,args.id)
            else:
                result=act(conn,ctx,args.id,args.event,Path(os.environ["UC_LOCAL_INCIDENTS"]))
            print(json.dumps(result,ensure_ascii=False))
        return 0
    except Exception:
        print("operation_denied_or_failed")
        return 1


if __name__=="__main__":
    raise SystemExit(main())
