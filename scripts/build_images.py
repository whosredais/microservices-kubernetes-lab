"""Construit les images versionnées ; le login GHCR est fait par l'action dédiée."""
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

p=argparse.ArgumentParser(); p.add_argument('--repository',required=True); p.add_argument('--publish',action='store_true')
a=p.parse_args(); repository=a.repository
def run(command):
    print('$ '+' '.join(command),flush=True)
    subprocess.run(command,check=True)
def build(role,version,broken=False):
    tag=role+'-'+version+('-broken' if broken else '')
    run(['docker','build','--build-arg','SERVICE='+role+'-service','--build-arg',
         'PORT='+str({'user':8081,'product':8082,'order':8083}[role]),'--build-arg',
         'SIMULATE_FAILURE='+str(broken).lower(),'-t',repository+':'+tag,
         '--label','org.opencontainers.image.source=https://github.com/whosredais/microservices-kubernetes-lab','.'])
    return tag

tags=[build(role,'1.0') for role in ['user','product','order']]
run([sys.executable,'scripts/test_stack.py','--repository',repository])
run([shutil.which('mvn.cmd') or shutil.which('mvn'),'-B','-ntp','-pl','user-service','package','-Dlab.api-version=1.1'])
tags+=[build('user','1.1'),build('user','1.1',True)]
Path('reports').mkdir(exist_ok=True)
result={'repository':repository,'images':{}}
for tag in tags:
    if a.publish:
        output=subprocess.check_output(['docker','push',repository+':'+tag],text=True)
        print(output,flush=True)
        digest=re.findall(r'digest: (sha256:[0-9a-f]{64})',output)[-1]
        # Le manifeste distant doit être relisible depuis le registre.
        manifest=json.loads(subprocess.check_output(['docker','manifest','inspect',repository+':'+tag],text=True))
        platform_digest=digest
        if 'manifests' in manifest:
            platform=next(m for m in manifest['manifests'] if m.get('platform',{}).get('architecture')=='amd64' and m.get('platform',{}).get('os')=='linux')
            platform_digest=platform['digest']
            manifest=json.loads(subprocess.check_output(['docker','manifest','inspect',repository+'@'+platform_digest],text=True))
        assert manifest.get('config') and manifest.get('layers')
        result['images'][tag]={'tag':repository+':'+tag,'digest':digest,'platformDigest':platform_digest,'image':repository+':'+tag+'@'+digest}
    else:
        result['images'][tag]={'tag':repository+':'+tag}
Path('reports/images.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
