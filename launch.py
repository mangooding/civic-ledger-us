"""Reuse only this project's server. Start it without a console when needed."""
import http.client,json,subprocess,sys,time,webbrowser
from pathlib import Path
root=Path(__file__).resolve().parent
def alive():
    c=http.client.HTTPConnection('127.0.0.1',8793,timeout=2)
    try:
        c.request('GET','/health')
        return json.loads(c.getresponse().read()).get('service')=='civic-ledger-us'
    except (OSError,ValueError,http.client.HTTPException):
        return False
    finally:c.close()
if __name__=='__main__':
    if not alive():
        exe=Path(sys.executable).with_name('pythonw.exe')
        proc=subprocess.Popen([str(exe) if exe.is_file() else sys.executable,'-X','utf8',str(root/'server.py')],cwd=root,
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(450):
            if alive():break
            if proc.poll() is not None:break
            time.sleep(.2)
        if not alive():sys.exit('Server unavailable. Run python -X utf8 server.py to diagnose port 8793.')
    if '--quiet' not in sys.argv:
        webbrowser.open('http://127.0.0.1:8793/'+('admin/' if '--admin' in sys.argv else ''))
