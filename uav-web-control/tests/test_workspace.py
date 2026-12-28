import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
from webapp.app import create_app
from webapp.connections import discover
from webapp.manager import Manager

class WorkspaceTests(unittest.TestCase):
    def test_discovery_counts_types_and_limit(self):
        n=SimpleNamespace(get_node_names_and_namespaces=lambda:[('ap','/'),('reader','/lab')],get_topic_names_and_types=lambda:[('/t'+str(i),['std_msgs/msg/String']) for i in range(120)],count_publishers=lambda name:1,count_subscribers=lambda name:2)
        d=discover(n)
        self.assertEqual([r['name'] for r in d['nodes']],['/ap','/lab/reader'])
        self.assertEqual(d['total_topics'],120)
        self.assertEqual(len(d['topics']),100)
        self.assertEqual(d['topics'][0]['publishers'],1)
        self.assertEqual(d['topics'][0]['subscribers'],2)

    def test_cache_unknown_age_and_deferred(self):
        with tempfile.TemporaryDirectory() as root:
            m=Manager(root)
            self.assertIsNone(m.connections()['age_s'])
            m.graph['updated_wall']=time.monotonic()-20
            m.active=True
            d=m.connections()
            self.assertGreaterEqual(d['age_s'],20)
            self.assertTrue(d['refresh_deferred'])

    def test_comparison_old_runs_and_mismatched_configs(self):
        with tempfile.TemporaryDirectory() as root:
            for name,alt in [('a',3),('b',4)]:
                d=Path(root)/name;d.mkdir()
                (d/'summary.json').write_text(json.dumps({'outcome':'success','config':{'altitude':alt,'mission_type':'hover'}}))
            client=TestClient(create_app(output=root))
            result=client.get('/api/compare?a=a&b=b')
            self.assertEqual(result.status_code,200)
            self.assertFalse(result.json()['same_config'])
            self.assertIsNone(result.json()['left']['performance'])
            self.assertEqual(client.get('/api/compare?a=..&b=b').status_code,404)
            self.assertEqual(client.get('/api/compare?a=missing&b=b').status_code,404)
            self.assertIsNone(client.get('/api/connections').json()['age_s'])
            client.close()

    def test_comparison_same_config(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ['a','b']:
                d=Path(root)/name;d.mkdir()
                (d/'summary.json').write_text(json.dumps({'config':{'altitude':3,'mission_type':'hover'}}))
            client=TestClient(create_app(output=root))
            self.assertTrue(client.get('/api/compare?a=a&b=b').json()['same_config'])
            client.close()

    def test_static_dom_contracts(self):
        from html.parser import HTMLParser
        from collections import Counter
        import re
        class Tags(HTMLParser):
            def __init__(self):super().__init__();self.ids=[];self.scripts=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if 'id' in a:self.ids.append(a['id'])
                if tag=='script' and 'src' in a:self.scripts.append(a['src'])
        root=Path(__file__).resolve().parents[1]/'webapp/static'
        parser=Tags();parser.feed((root/'index.html').read_text())
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        dynamic={'routePreviewPlot'}
        refs=set()
        for src in parser.scripts:
            self.assertTrue((root/Path(src).name).exists())
            refs.update(re.findall(r"\$\('([^']+)'\)",(root/Path(src).name).read_text()))
        self.assertFalse(refs-set(parser.ids)-dynamic)
        self.assertNotIn('cameraImage',parser.ids)
