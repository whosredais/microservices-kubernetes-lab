"""Écrit les manifestes depuis les digests réellement publiés, sans dépendance YAML."""
from pathlib import Path
import argparse
import json
import yaml

p=argparse.ArgumentParser(); p.add_argument('--images',required=True); p.add_argument('--output',default='k8s-manifests')
a=p.parse_args(); images=json.loads(Path(a.images).read_text())['images']
out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
def put(name,obj): (out/name).write_text(yaml.safe_dump(obj,sort_keys=False),encoding='utf-8')
NS='microservices-lab'
put('namespace.yaml',{'apiVersion':'v1','kind':'Namespace','metadata':{'name':NS,'labels':{'app.kubernetes.io/part-of':'microservices-kubernetes-lab'}}})
put('configmap.yaml',{'apiVersion':'v1','kind':'ConfigMap','metadata':{'name':'service-urls','namespace':NS},'data':{
 'USER_SERVICE_URL':'http://user-service:8081','PRODUCT_SERVICE_URL':'http://product-service:8082','ORDER_SERVICE_URL':'http://order-service:8083'}})
for role,port in [('user',8081),('product',8082),('order',8083)]:
    name=role+'-service'
    container={'name':name,'image':images[role+'-1.0']['image'],'imagePullPolicy':'IfNotPresent',
     'ports':[{'name':'http','containerPort':port}],
     'envFrom':[{'configMapRef':{'name':'service-urls'}}],
     'env':[{'name':'JAVA_TOOL_OPTIONS','value':'-Xms32m -Xmx64m -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -Xss256k'}],
     'startupProbe':{'httpGet':{'path':'/actuator/health/liveness','port':'http'},'periodSeconds':3,'timeoutSeconds':3,'failureThreshold':60},
     'livenessProbe':{'httpGet':{'path':'/actuator/health/liveness','port':'http'},'periodSeconds':10,'timeoutSeconds':3,'failureThreshold':3},
     'readinessProbe':{'httpGet':{'path':'/actuator/health/readiness','port':'http'},'periodSeconds':3,'timeoutSeconds':3,'failureThreshold':2},
     'resources':{'requests':{'cpu':'100m','memory':'192Mi'},'limits':{'cpu':'750m','memory':'256Mi'}},
     'lifecycle':{'preStop':{'exec':{'command':['sh','-c','sleep 5']}}},
     'securityContext':{'allowPrivilegeEscalation':False,'capabilities':{'drop':['ALL']},'runAsNonRoot':True}}
    deployment={'apiVersion':'apps/v1','kind':'Deployment','metadata':{'name':name,'namespace':NS,'labels':{'app':name}},
      'spec':{'replicas':2,'revisionHistoryLimit':10,'progressDeadlineSeconds':300,'minReadySeconds':2,
      'strategy':{'type':'RollingUpdate','rollingUpdate':{'maxUnavailable':0,'maxSurge':1}},
      'selector':{'matchLabels':{'app':name}},'template':{'metadata':{'labels':{'app':name}},
      'spec':{'terminationGracePeriodSeconds':20,'containers':[container]}}}}
    put(role+'-deployment.yaml',deployment)
    if role=='user':
        for tag,filename in [('user-1.1','user-deployment-v1.1.yaml'),('user-1.1-broken','user-deployment-broken.yaml')]:
            variant=json.loads(json.dumps(deployment)); variant['spec']['template']['spec']['containers'][0]['image']=images[tag]['image']
            put(filename,variant)
    put(role+'-service.yaml',{'apiVersion':'v1','kind':'Service','metadata':{'name':name,'namespace':NS},
        'spec':{'type':'ClusterIP','selector':{'app':name},'ports':[{'name':'http','port':port,'targetPort':port}]}})
put('user-service-gateway.yaml',{'apiVersion':'v1','kind':'Service','metadata':{'name':'user-service-gateway','namespace':NS},
 'spec':{'type':'NodePort','selector':{'app':'user-service'},'ports':[{'name':'http','port':80,'targetPort':8081,'nodePort':30081}]}})
print('Manifestes écrits à partir des digests du registre.')
