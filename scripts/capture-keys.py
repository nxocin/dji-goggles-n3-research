import subprocess, pathlib
adb=r'C:\Users\<user>\AppData\Local\Programs\scrcpy\scrcpy-win64-v5.2\adb.exe'
out=pathlib.Path(r'C:\Users\<user>\N3-headtracking-study\getevent-all.txt')
with out.open('w') as f:
    p=subprocess.Popen([adb,'shell','getevent','-lt'],stdout=f,stderr=subprocess.STDOUT)
    print(p.pid)
