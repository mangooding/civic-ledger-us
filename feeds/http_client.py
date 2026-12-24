"""Public read-only requests with limited concurrency and short transient retries."""
import threading,time
import requests
gate=threading.BoundedSemaphore(4)
local=threading.local()
def issue(exc):
    response=getattr(exc,'response',None)
    return 'HTTP '+str(response.status_code) if response is not None else type(exc).__name__

def get(url,**kwargs):
    if not hasattr(local,"pool"):local.pool=requests.Session()
    for attempt in range(3):
        try:
            with gate:
                r=local.pool.get(url,**kwargs)
            if r.status_code not in (408,429,500,502,503,504) or attempt==2:
                return r
            if r.status_code==429 and not r.headers.get('Retry-After','').isdigit():return r
            delay=max(1+attempt*2,int(r.headers.get('Retry-After','0')) if r.headers.get('Retry-After','').isdigit() else 0)
            if delay>15:return r
            r.close()
        except (requests.ConnectionError,requests.Timeout) as e:
            if isinstance(e,requests.exceptions.SSLError) and 'EOF' not in str(e):raise
            if attempt==2:raise
            local.pool.close()
            local.pool=requests.Session()
            delay=2+4*attempt
        time.sleep(delay)
