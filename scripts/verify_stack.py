"""Real network checks, repeatable traffic and raw proof from Prometheus/Loki."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
import requests

out=Path('evidence');out.mkdir(exist_ok=True)
def wait(url, params=None, check=lambda r:r.ok, timeout=120, auth=None):
    deadline=time.monotonic()+timeout
    last='no response'
    while time.monotonic()<deadline:
        try:
            r=requests.get(url,params=params,timeout=5,auth=auth)
            last=r.text[:300]
            if check(r):return r
        except requests.RequestException as e:last=str(e)
        time.sleep(2)
    raise RuntimeError(f'{url}: {last}')

wait('http://localhost:8000/health')
wait('http://localhost:9090/-/ready')
wait('http://localhost:3100/ready')
password=os.environ['GRAFANA_ADMIN_PASSWORD']
wait('http://localhost:3000/api/health')
assert requests.get('http://localhost:3000/api/dashboards/uid/converter',auth=('admin',password),timeout=10).ok
# Warm up all series before collecting a rate over multiple scrapes.
for query in [{'value':25},{'value':'bad'},{'value':25,'simulate_error':1}]:
    requests.get('http://localhost:8000/api/convert',params=query,timeout=5)
time.sleep(6)
counts={'200':0,'400':0,'503':0}
for i in range(40):
    params={'value':i,'unit':'c_to_f','delay_ms':350 if i%5==0 else 10}
    expected=200
    if i%7==0:params['value']='invalid';expected=400
    elif i%9==0:params['simulate_error']=1;expected=503
    r=requests.get('http://localhost:8000/api/convert',params=params,timeout=5)
    assert r.status_code==expected,(params,r.status_code,r.text)
    counts[str(r.status_code)]+=1
    time.sleep(.7)
def prom(expr):
    return wait('http://localhost:9090/api/v1/query',{'query':expr},
                lambda r:r.ok and r.json().get('data',{}).get('result') and all(float(x['value'][1])>0 for x in r.json()['data']['result'])).json()
up=prom('up{job="converter"}')
requests_metric=prom('sum by(status) (http_requests_total{job="converter",route="/api/convert"})')
p95=prom('histogram_quantile(0.95, sum by(le) (rate(http_request_duration_seconds_bucket{job="converter",route="/api/convert"}[1m])))')
errors=prom('sum(http_requests_total{job="converter",status=~"5.."})')
alert=prom('ALERTS{alertname="ConverterErrorsDetected",alertstate="firing"}')
loki=wait('http://localhost:3100/loki/api/v1/query_range',{'query':'{job="converter",level="ERROR"}','limit':20},
          lambda r:r.ok and len(r.json().get('data',{}).get('result',[]))>0).json()
warning=wait('http://localhost:3100/loki/api/v1/query_range',{'query':'{job="converter",level="WARNING"}','limit':20},
          lambda r:r.ok and len(r.json().get('data',{}).get('result',[]))>0).json()
assert any(json.loads(v[1]).get('student_id')=='20222022434' for s in loki['data']['result'] for v in s['values'])
proof={'verified_at':datetime.now(timezone.utc).isoformat(),'student':'Ahmet Cerit','student_id':'20222022434',
       'traffic_counts':counts,'prometheus_up':up,'request_counters':requests_metric,'p95_latency':p95,
       'server_errors':errors,'firing_alert':alert,'loki_error_search':loki,'loki_warning_search':warning,
       'deployment_scope':'Docker Compose deployment; CI runner deployment is temporary, local deployment persists until stopped.'}
(out/'verification.json').write_text(json.dumps(proof,indent=2))
print(json.dumps({'result':'PASS','traffic_counts':counts,'p95':p95['data']['result'],'alert':'firing','loki_error_streams':len(loki['data']['result'])},indent=2))
