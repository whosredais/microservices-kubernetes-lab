"""Contrôles HTTP réels des trois images sur un réseau Docker isolé."""
from pathlib import Path
import argparse
import json
import subprocess
import time
import urllib.request
import uuid

def docker(*args): return subprocess.check_output(['docker',*args],text=True).strip()
def get(url):
    with urllib.request.urlopen(url,timeout=6) as r: return r.status,json.load(r)
def wait(base):
    end=time.monotonic()+150
    while time.monotonic()<end:
        try:
            if get(base+'/actuator/health/readiness')[1]['status']=='UP': return
        except OSError: pass
        time.sleep(2)
    raise RuntimeError('Le service ne devient pas prêt : '+base)

def check(repository):
    network='micro-lab-test-'+uuid.uuid4().hex[:8]
    ids={}; urls={}
    docker('network','create',network)
    try:
        for role,port in [('product',8082),('order',8083),('user',8081)]:
            ids[role]=docker('run','-d','--network',network,'--network-alias',role+'-service',
                '--memory=256m','-p','127.0.0.1::'+str(port),
                '-e','PRODUCT_SERVICE_URL=http://product-service:8082',
                '-e','ORDER_SERVICE_URL=http://order-service:8083',
                '-e','USER_SERVICE_URL=http://user-service:8081',
                '-e','JAVA_TOOL_OPTIONS=-Xms32m -Xmx64m -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -Xss256k',
                repository+':'+role+'-1.0')
            hostport=docker('port',ids[role],str(port)+'/tcp').rsplit(':',1)[1]
            urls[role]='http://127.0.0.1:'+hostport
        for url in urls.values(): wait(url)
        users=get(urls['user']+'/users')[1]; assert len(users)==2 and users[0]['name']=='Alice'
        overview=get(urls['user']+'/users/1/overview')[1]
        assert overview['products'][0]['id']==101 and overview['orders'][0]['id']==1001
        details=get(urls['order']+'/orders/1001/details')[1]
        assert details['user']['name']=='Alice' and details['product']['name']=='Clavier'
        result={'users':users,'overview':overview,'orderDetails':details,'allReadiness':'UP','allHttpStatus':200}
        Path('reports').mkdir(exist_ok=True)
        Path('reports/docker-stack.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result),flush=True)
    finally:
        Path('reports').mkdir(exist_ok=True)
        for role,id in ids.items():
            p=subprocess.run(['docker','logs',id],capture_output=True,text=True)
            Path('reports/docker-'+role+'.log').write_text(p.stdout+p.stderr,encoding='utf-8')
            subprocess.run(['docker','rm','-f',id],capture_output=True)
        subprocess.run(['docker','network','rm',network],capture_output=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--repository',required=True)
    check(p.parse_args().repository)
