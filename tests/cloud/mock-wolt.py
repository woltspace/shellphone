#!/tmp/clean/bin/python
import sys,shlex,subprocess,os
assert sys.argv[1:7]==["session","send","test-session","--from","shellphone","--key"]
prompt=sys.stdin.read()
args=shlex.split(prompt.split("Reply in this thread with:\n")[1].split(" <<")[0])
assert args[0].startswith("SHELLPHONE_STATE=") and args[4:6]==["reply","chat"]
subprocess.run(args[1:],input="fixture answer",text=True,check=True)
with open("/tmp/deliveries","a") as f:f.write(sys.argv[7]+"\n")
