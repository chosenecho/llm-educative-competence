import subprocess,os
pid=subprocess.check_output(['systemctl','show','-p','MainPID','--value','ka-dsh.service']).decode().strip()
os.execvp('nsenter',['nsenter','-t',pid,'-m','--root','--','/node/bin/node','/work/reading-host-smoke.mjs'])

