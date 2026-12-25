import subprocess, time, json, hashlib, os, winsound
ADB=r"C:\Users\<user>\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
OUT=r"C:\Users\<user>\N3-headtracking-study"
def sh(cmd):
    return subprocess.check_output([ADB,"shell",cmd], text=True).strip()
def latest():
    return sh("ls -td /blackbox/flight*/gls_flyctrl/GFLY-*.DAT | head -1")
def size(path):
    return int(sh(f"stat -c %s {path}"))
path=latest()
meta={"path":path,"segments":[]}
print("PATH",path,flush=True)
# 5s prep
winsound.Beep(660,200); time.sleep(5)
segs=[("still",1),("yaw",2),("pitch",3)]
for name,beeps in segs:
    for _ in range(beeps):
        winsound.Beep(880,250); time.sleep(0.35)
    start=size(path); t0=time.time()
    print(name,"start",start,flush=True)
    time.sleep(20)
    end=size(path); t1=time.time()
    length=end-start
    print(name,"end",end,"len",length,flush=True)
    # extract appended range, binary safe
    cmd=f"tail -c +{start+1} {path} | head -c {length}"
    data=subprocess.check_output([ADB,"exec-out",cmd])
    fn=os.path.join(OUT,f"phase6-{name}.bin")
    with open(fn,"wb") as f: f.write(data)
    meta["segments"].append({"name":name,"start_offset":start,"end_offset":end,"length":length,"captured":len(data),"t0":t0,"t1":t1,"sha256":hashlib.sha256(data).hexdigest(),"file":fn})
    if name!="pitch":
        winsound.Beep(440,200); time.sleep(5)
winsound.Beep(880,900)
with open(os.path.join(OUT,"phase6-capture.json"),"w") as f: json.dump(meta,f,indent=2)
print(json.dumps(meta,indent=2),flush=True)
