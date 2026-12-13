"""Exercices Kubernetes réels, limités au namespace microservices-lab."""
from pathlib import Path
from datetime import datetime,timezone
import argparse
import json
import socket
import subprocess
import time
import urllib.request
import urllib.error

p=argparse.ArgumentParser(); p.add_argument('--kubectl',default='kubectl'); p.add_argument('--kubeconfig',required=True)
p.add_argument('--context',default='codex-micro-k8s'); p.add_argument('--proofs',required=True)
a=p.parse_args(); ROOT=Path(__file__).resolve().parent; Y=ROOT/'k8s-manifests'; P=Path(a.proofs).resolve(); P.mkdir(parents=True,exist_ok=True)
BASE=[a.kubectl,'--kubeconfig',a.kubeconfig,'--context',a.context,'-n','microservices-lab']
I=json.loads((ROOT/'images-publiees.json').read_text())['images']
TRANSCRIPT=P/'commandes-et-resultats.log'; TRANSCRIPT.write_text('',encoding='utf-8')
def log(s):
    print(s,flush=True)
    with TRANSCRIPT.open('a',encoding='utf-8') as f:f.write(s+'\n')
def k(*cmd,check=True,record=True,timeout=390):
    if record:log('\n$ kubectl --context '+a.context+' -n microservices-lab '+' '.join(cmd))
    r=subprocess.run(BASE+list(cmd),capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
    if record:log(r.stdout.rstrip()+'\n'+r.stderr.rstrip())
    if check and r.returncode:raise RuntimeError('kubectl: '+' '.join(cmd)+'\n'+r.stdout+r.stderr)
    return r
def obj(*cmd):return json.loads(k(*cmd,'-o','json',record=False).stdout)
def save(name,data):(P/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def apply(name):k('apply','-f',str(Y/name))
def active(role):return [x for x in obj('get','pods','-l','app='+role+'-service')['items'] if not x['metadata'].get('deletionTimestamp')]
def ready(role,count,tag=None):
    end=time.monotonic()+330
    while time.monotonic()<end:
        pods=active(role)
        if len(pods)==count and all(any(c['type']=='Ready' and c['status']=='True' for c in x['status'].get('conditions',[])) and
               (tag is None or x['spec']['containers'][0]['image']==I[tag]['image']) for x in pods):return pods
        time.sleep(2)
    raise RuntimeError('Pods non prêts : '+role)
def snap(prefix):
    for resource in ['deployments','pods','services','endpointslices']:save(prefix+'-'+resource+'.json',obj('get',resource))
    k('get','deployments,pods,services','-o','wide')
def uids(role):return {x['metadata']['uid'] for x in active(role)}
def rollout(role):k('rollout','status','deployment/'+role+'-service','--timeout=330s')

class Forward:
    def __init__(self,resource='service/user-service-gateway',target=80):self.resource=resource;self.target=target
    def __enter__(self):
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.output=(P/'port-forward.log').open('a',encoding='utf-8')
        self.process=subprocess.Popen(BASE+['port-forward',self.resource,str(self.port)+':'+str(self.target),'--address=127.0.0.1'],stdout=self.output,stderr=subprocess.STDOUT)
        end=time.monotonic()+60
        while time.monotonic()<end:
            try:
                assert self.get('/actuator/health/readiness')[1]['status']=='UP';return self
            except OSError:time.sleep(1)
        self.__exit__();raise RuntimeError('Port-forward indisponible')
    def get(self,path):
        try:
            with urllib.request.urlopen('http://127.0.0.1:'+str(self.port)+path,timeout=10) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    def __exit__(self,*exc):
        self.process.terminate()
        try:self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        self.output.close()

def check_stack(version='1.0'):
    with Forward() as f:
        status,users=f.get('/users'); assert status==200 and users[0]['name']=='Alice'
        assert users[0]['loyaltyTier']==('gold' if version=='1.1' else 'standard')
        status,overview=f.get('/users/1/overview')
        assert status==200 and overview['orders'][0]['id']==1001 and overview['products'][0]['id']==101
        meta=f.get('/meta')[1];assert meta['version']==version
        assert f.get('/actuator/health/liveness')[1]['status']=='UP'
    with Forward('service/order-service',8083) as f:
        status,details=f.get('/orders/1001/details');assert status==200
        assert details['user']['name']=='Alice' and details['product']['name']=='Clavier'
        assert f.get('/actuator/health/readiness')[1]['status']=='UP'
    return {'httpStatus':200,'users':users,'overview':overview,'orderDetails':details,'userVersion':version}

PROBE_IMAGE='nginx:stable-alpine@sha256:f0727776f9401cbf050049551a438f4a5343b007220b14c9432af54a0bb9a849'
def probe_start(name):
    code='errors=0; i=0; while [ "$i" -lt 2400 ]; do if wget -q -T 3 -O /dev/null http://user-service:8081/users; then echo HTTP_OK; else echo HTTP_ERROR; errors=$((errors+1)); fi; i=$((i+1)); if [ -f /tmp/stop ] && [ "$i" -ge 100 ]; then break; fi; sleep 0.25; done; echo ERRORS=$errors'
    k('run',name,'--image='+PROBE_IMAGE,'--restart=Never','--labels=role=probe','--command','--','sh','-c',code)
    k('wait','--for=jsonpath={.status.phase}=Running','pod/'+name,'--timeout=120s')
def probe_stop(name,prefix):
    k('exec',name,'--','touch','/tmp/stop');end=time.monotonic()+60
    while time.monotonic()<end:
        state=obj('get','pod',name)['status']['phase']
        if state in {'Succeeded','Failed'}:break
        time.sleep(1)
    output=k('logs',name).stdout;(P/(prefix+'-http.log')).write_text(output,encoding='utf-8')
    assert state=='Succeeded'
    successes=output.count('HTTP_OK');errors=output.count('HTTP_ERROR');assert successes+errors>=100
    k('delete','pod',name,'--wait=true')
    return {'successfulRequests':successes,'failedRequests':errors}

log('Lab microservices Kubernetes — '+datetime.now(timezone.utc).isoformat())
save('00-versions.json',obj('version'));save('01-nodes.json',obj('get','nodes'));k('cluster-info');k('get','nodes')
if k('get','namespace','microservices-lab','--ignore-not-found',record=False).stdout.strip():raise RuntimeError('Namespace déjà présent ; ne pas remplacer un lab existant.')
apply('namespace.yaml');apply('configmap.yaml')
for role in ['product','order','user']:apply(role+'-service.yaml');apply(role+'-deployment.yaml')
apply('user-service-gateway.yaml')
for role in ['product','order','user']:rollout(role);ready(role,2,role+'-1.0')
snap('02-initial-six-pods')
save('03-appels-internes.json',check_stack())
userpod=active('user')[0]['metadata']['name']
dns=k('exec',userpod,'--','sh','-c','nslookup product-service.microservices-lab.svc.cluster.local; nslookup order-service.microservices-lab.svc.cluster.local; wget -qO- http://product-service:8082/health; echo; wget -qO- http://order-service:8083/health; echo').stdout
(P/'03-dns-depuis-user.log').write_text(dns,encoding='utf-8')
for role in ['user','product','order']:
    output=k('logs','-l','app='+role+'-service','--tail=100','--prefix=true').stdout
    assert 'Started '+role.title()+'ServiceApplication' in output
    (P/('03-logs-'+role+'.log')).write_text(output,encoding='utf-8')

original={'user':uids('user'),'order':uids('order')}
service_before=obj('get','service','product-service')['spec']['clusterIP']
k('scale','deployment','product-service','--replicas=4');rollout('product');ready('product',4,'product-1.0');snap('04-product-four')
assert uids('user')==original['user'] and uids('order')==original['order']
k('scale','deployment','product-service','--replicas=1');rollout('product');ready('product',1,'product-1.0');snap('05-product-one')
assert uids('user')==original['user'] and uids('order')==original['order']
assert obj('get','service','product-service')['spec']['clusterIP']==service_before
save('05-appels-apres-scaling.json',check_stack())

probe_start('probe-healing')
old=active('user')[0];start=time.monotonic()
k('delete','pod',old['metadata']['name'],'--wait=false')
k('wait','--for=delete','pod/'+old['metadata']['name'],'--timeout=120s')
new=ready('user',2,'user-1.0');newuids={x['metadata']['uid'] for x in new}
assert old['metadata']['uid'] not in newuids
replacement=next(x for x in new if x['metadata']['uid'] not in original['user'])
healing={'deletedName':old['metadata']['name'],'deletedUid':old['metadata']['uid'],
 'replacementName':replacement['metadata']['name'],'replacementUid':replacement['metadata']['uid'],'seconds':round(time.monotonic()-start,2)}
healing['http']=probe_stop('probe-healing','06-healing');save('06-self-healing.json',healing);snap('06-apres-healing')
save('06-appels-apres-healing.json',check_stack())

probe_start('probe-update');apply('user-deployment-v1.1.yaml');rollout('user');ready('user',2,'user-1.1')
update=probe_stop('probe-update','07-update');save('07-api-user-v1.1.json',check_stack('1.1'));snap('07-user-v1.1')
# Retour explicite à 1.0 pour tester ensuite le rollback d'une 1.1 défectueuse.
k('rollout','undo','deployment/user-service');rollout('user');ready('user',2,'user-1.0');apply('user-deployment.yaml');save('08-base-restauree.json',check_stack())

probe_start('probe-bug');apply('user-deployment-broken.yaml');rollout('user');ready('user',2,'user-1.1-broken')
with Forward() as f:
    status,error=f.get('/users');readiness=f.get('/actuator/health/readiness')[1]
    assert status==500 and error['simulation'] and readiness['status']=='UP'
bug={'httpStatus':status,'body':error,'readiness':readiness,'rolloutCompleted':True,'podsReady':2}
save('09-http500-probes-vertes.json',bug);snap('09-user-broken')
start=time.monotonic();k('rollout','undo','deployment/user-service');rollout('user');ready('user',2,'user-1.0')
rollback_seconds=round(time.monotonic()-start,2)
apply('user-deployment.yaml')
bug_traffic=probe_stop('probe-bug','10-bug-et-rollback');assert bug_traffic['failedRequests']>0
save('10-api-apres-rollback.json',check_stack());snap('10-final')
k('rollout','history','deployment/user-service')
k('get','events','--sort-by=.metadata.creationTimestamp');save('11-events.json',obj('get','events'))
save('11-warnings.json',obj('get','events','--field-selector','type=Warning'))
assert len(ready('user',2,'user-1.0'))==2 and len(ready('product',1,'product-1.0'))==1 and len(ready('order',2,'order-1.0'))==2
result={'date':datetime.now(timezone.utc).isoformat(),'context':a.context,'namespace':'microservices-lab',
 'initialReplicas':{'user':2,'product':2,'order':2},'productScaling':[2,4,1],
 'userAndOrderUidsUnchangedDuringProductScaling':True,'productServiceIpUnchanged':True,
 'dnsAndRealApplicationCallsVerified':True,'selfHealing':healing,'rollingUpdate':update,
 'businessBug':bug,'bugAndRollbackTraffic':bug_traffic,'rollbackSeconds':rollback_seconds,
 'finalReplicas':{'user':2,'product':1,'order':2},'finalUserVersion':'1.0','probes':['startup','liveness','readiness'],
 'gateway':{'kind':'Service NodePort','nodePort':30081,'layer7Gateway':False},
 'registry':'ghcr.io/whosredais/microservices-kubernetes-lab','imagesPublic':True,
 'imageBuildRun':'https://github.com/whosredais/microservices-kubernetes-lab/actions/runs/49114802242',
 'limits':['Un seul noeud : aucune tolérance à la panne du noeud démontrée.',
           'Données statiques de démonstration ; aucune base persistante ni authentification.',
           'Les mesures HTTP ne constituent pas une garantie absolue de disponibilité.']}
save('LAB-RESULTATS.json',result);(ROOT/'LAB-RESULTATS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
log('\nLAB TERMINE : '+json.dumps(result,ensure_ascii=False))
