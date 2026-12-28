import subprocess,sys,pathlib
r=subprocess.run([sys.executable,"probe/barge_rates.py"],capture_output=True,text=True); pathlib.Path("probe/out.txt").write_text(r.stdout+r.stderr)
