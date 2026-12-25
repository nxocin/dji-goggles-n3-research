import subprocess, time, json, hashlib, os, sys
ADB=r"C:\Users\<user>\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
OUT=r"C:\Users\<user>\N3-headtracking-study"
name=sys.argv[1]
def sh(cmd): return subprocess.check_output([ADB,"shell",cmd], text=True).strip()
path=sh("ls /blackbox/flight*/gls_flyctrl/GFLY-*.DAT | sort | tail -1")
raw_start=int(sh(f"stat -c %s {path}")); t0=time.time()
start=(raw_start//4096)*4096
print(name,"path",path,"raw_start",raw_start,"aligned_start",start,flush=True)
time.sleep(20)
raw_end=int(sh(f"stat -c %s {path}")); t1=time.time()
end=(raw_end//4096)*4096
blocks=(end-start)//4096
print(name,"raw_end",raw_end,"aligned_end",end,"blocks",blocks,flush=True)
data=subprocess.check_output([ADB,"exec-out",f"dd if={path} bs=4096 skip={start//4096} count={blocks} 2>/dev/null"])
fn=os.path.join(OUT,f"phase7-{name}.bin")
open(fn,"wb").write(data)
meta={"name":name,"path":path,"raw_start":raw_start,"raw_end":raw_end,"start_offset":start,"end_offset":end,"length":end-start,"captured":len(data),"t0":t0,"t1":t1,"sha256":hashlib.sha256(data).hexdigest()}
json.dump(meta,open(os.path.join(OUT,f"phase7-{name}.json"),"w"),indent=2)
print(json.dumps(meta),flush=True)
