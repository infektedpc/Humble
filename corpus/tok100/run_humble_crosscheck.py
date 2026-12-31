import json, subprocess, tempfile, os, sys
man=json.load(open('corpus/tok100/manifest.json'))
ok=[]; fail=[]
for p in man['programs']:
    src='corpus/tok100/'+p['program']; exp=p['expected_stdout']
    with tempfile.TemporaryDirectory() as d:
        hum=os.path.join(d,'p.hum')
        r=subprocess.run(['python3','tools/tok2humble',src,'-o',hum],capture_output=True,text=True)
        if r.returncode!=0:
            fail.append((p['name'],'transpile: '+(r.stderr or r.stdout).strip().splitlines()[-1][:160])); continue
        r=subprocess.run([os.path.abspath('humble'),'run',hum],capture_output=True,text=True,cwd=d)
        if r.returncode!=0:
            fail.append((p['name'],'run rc=%d: %s'%(r.returncode,(r.stderr or r.stdout).strip().splitlines()[-1][:160] if (r.stderr or r.stdout).strip() else ''))); continue
        if r.stdout!=exp:
            fail.append((p['name'],'output mismatch got %r want %r'%(r.stdout[:80],exp[:80]))); continue
        ok.append(p['name'])
print(f"PASS {len(ok)}/100")
for n,c in fail: print("FAIL",n,"|",c)
