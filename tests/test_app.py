import json
import pytest
from app import create_app

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ENABLE_DEMO_ERRORS", "false")
    monkeypatch.delenv("LOG_FILE", raising=False)
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()

def test_health_and_identity(client):
    r=client.get('/health')
    assert r.status_code == 200 and r.json['status'] == 'ok'
    assert r.json['student_id'] == '20222022434'
    assert len(r.headers['X-Request-ID']) == 32

@pytest.mark.parametrize('value,unit,expected',[(0,'c_to_f',32),(212,'f_to_c',100),(1.609344,'km_to_mi',1),(1,'mi_to_km',1.609344)])
def test_conversions(client,value,unit,expected):
    r=client.get('/api/convert',query_string={'value':value,'unit':unit})
    assert r.status_code == 200 and r.json['result'] == pytest.approx(expected)

@pytest.mark.parametrize('query',[{}, {'value':'bad'}, {'value':'nan'}, {'value':'inf'}, {'value':'1','unit':'bad'}, {'value':'1','delay_ms':'-1'}, {'value':'1','delay_ms':'1001'}, {'value':'1e308','unit':'c_to_f'}])
def test_invalid_input(client,query):
    assert client.get('/api/convert',query_string=query).status_code == 400

def test_demo_failure_is_explicitly_enabled(client,monkeypatch):
    url='/api/convert?value=25&simulate_error=1'
    assert client.get(url).status_code == 200
    monkeypatch.setenv('ENABLE_DEMO_ERRORS','true')
    assert client.get(url).status_code == 503

def test_metrics_count_status_and_latency(client):
    client.get('/api/convert?value=0')
    client.get('/api/convert?value=bad')
    metrics=client.get('/metrics').text
    assert 'http_requests_total{method="GET",route="/api/convert",status="200"} 1.0' in metrics
    assert 'http_requests_total{method="GET",route="/api/convert",status="400"} 1.0' in metrics
    assert 'http_request_duration_seconds_count{route="/api/convert"} 2.0' in metrics
    assert 'route="/metrics"' not in metrics

def test_missing_route_has_bounded_label(client):
    client.get('/random-path')
    assert 'route="unmatched",status="404"' in client.get('/metrics').text

def test_json_logs_have_all_levels(monkeypatch,tmp_path):
    path=tmp_path/'app.jsonl'
    monkeypatch.setenv('LOG_FILE',str(path))
    monkeypatch.setenv('ENABLE_DEMO_ERRORS','true')
    client=create_app().test_client()
    for q in ['value=1','value=bad','value=1&simulate_error=1']:
        client.get('/api/convert?'+q)
    logs=[json.loads(line) for line in path.read_text().splitlines()]
    assert {'INFO','WARNING','ERROR'} <= {x['level'] for x in logs}
    assert all(x['student_id']=='20222022434' for x in logs)
    assert len([x for x in logs if x.get('request_id')])==3

def test_web_page_identity(client):
    assert 'Ahmet Cerit' in client.get('/').text
