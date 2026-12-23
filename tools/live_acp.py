"""Opt-in handshake only. No prompt or file context."""
import subprocess as sp,tempfile,json,sys,time,socket
from pathlib import Path
worker=Path.cwd()/"adapters/main.py"
with tempfile.TemporaryDirectory() as d:
 a,b=socket.socketpair()
 p=sp.Popen(["/usr/bin/python3","-I","-u",worker],stdin=b,stdout=b,cwd=d)
 b.close()
 a.settimeout(40)
 r=a.makefile("rb")
 try:
  for n,op,arg in [(1,":opencode",""),(2,":acp","codex")]:
   a.sendall(json.dumps(dict(id=n,op=op,arg=arg,source="",path="",at=0,rev=0)).encode()+b"\n")
  done=set();ok=set()
  while len(done)<2:
   line=r.readline()
   if not line:break
   m=json.loads(line)
   if m["tag"] in ("error","done"):done.add(m["id"])
   if m["text"].startswith("+ Session ready"):ok.add(m["id"])
   if m["text"].startswith("+") or m["tag"]=="error": print(m["id"],m["tag"],m["text"][:90],flush=True)
  assert ok=={1,2} and len(done)==2
 finally:
  r.close();a.close();p.wait(timeout=6)