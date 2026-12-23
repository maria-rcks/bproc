#!/usr/bin/env python3
"""Every character there is, in the command lines of sleeping processes, as `ps` and `pgrep` print it.

usage: chars.py BPROC [LOCALE], as root in a throwaway container with /tmp/zoo-wait
"""
import subprocess, os, sys, time
env={"PATH":"/usr/bin:/bin","LC_ALL":sys.argv[2] if len(sys.argv) > 2 else "C.UTF-8","BPROC_WHY":"1"}
def run(p,*a): 
    r=subprocess.run([p,*a],executable=p,capture_output=True,env=env); return r.stdout,r.stderr,r.returncode
os.makedirs("/k",exist_ok=True)
for t in ("ps","pgrep","pkill"):
    if not os.path.lexists("/k/"+t): os.symlink(os.path.abspath(sys.argv[1]),"/k/"+t)
cps=[c for c in range(1,0x110000) if not 0xd800<=c<0xe000]
bad={}; handed=0; 
N=1500
for i in range(0,len(cps),N*20):
    ps=[]
    for j in range(i,min(i+N*20,len(cps)),N):
        w=b" ".join(b"%x="%c+chr(c).encode() for c in cps[j:j+N])
        ps.append(subprocess.Popen(["app",w,"END"],executable="/tmp/zoo-wait"))
    time.sleep(.05)
    for tool,args in (("pgrep",["-a","-f","END"]),("ps",["-ww","-C","zoo-wait","-o","pid,args"])):
        a=run("/usr/bin/"+tool,*args); b=run("/k/"+tool,*args)
        if b"to the original" in b[1]: handed+=1; continue
        if a[0]!=b[0]:
            for x,y in zip(a[0].split(b"\n"),b[0].split(b"\n")):
                for p,q in zip(x.split(b" "),y.split(b" ")):
                    if p!=q: bad.setdefault((tool,q.split(b"=")[-1][:4]),[]).append(p)
    for p in ps: p.kill(); p.wait()
for k, v in bad.items(): print(k, len(v), "differ, such as", v[:3])
print(f"{len(cps)} characters, {sum(map(len, bad.values()))} differences, {handed} lists by the original")
sys.exit(bool(bad))
