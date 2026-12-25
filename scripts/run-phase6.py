import subprocess,pathlib,os,sys
base=pathlib.Path(r"C:\Users\<user>\N3-headtracking-study")
prompt=(base/"phase6-prompt.txt").read_text(encoding="utf-8")
h=os.path.expandvars(r"%LOCALAPPDATA%\hermes\bin\hermes.exe")
cmd=[h,"-z",prompt,"--provider","nous","--model","upstage/solar-mini-4-5:free","--reasoning","medium","-t","file,terminal","--usage-file",str(base/"phase6-usage.json")]
with open(base/"phase6-output.txt","w",encoding="utf-8") as out:
    r=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT,text=True)
sys.exit(r.returncode)
