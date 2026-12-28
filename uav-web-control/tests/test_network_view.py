import unittest
from types import SimpleNamespace as Obj
from webapp.connections import discover


class NetworkView(unittest.TestCase):
    def test_names_and_transient_failure(self):
        endpoint = Obj(node_name='reader', node_namespace='/lab/')
        def send(name):
            if name == '/gone':
                raise RuntimeError('removed')
            return [endpoint,endpoint]
        node = Obj(get_node_names_and_namespaces=lambda:[('reader','/lab/')],
                   get_topic_names_and_types=lambda:[('/new',[]),('/gone',[])],
                   count_publishers=lambda n:2, count_subscribers=lambda n:0,
                   get_publishers_info_by_topic=send,
                   get_subscriptions_info_by_topic=lambda n:[])
        missing, current = discover(node)['topics']
        self.assertIn('error',missing)
        self.assertEqual(current['senders'],['/lab/reader'])
        self.assertEqual(current['receivers'],[])
        self.assertEqual(current['publishers'],2)
