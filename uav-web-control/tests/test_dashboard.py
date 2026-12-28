import json
import tempfile
import unittest
from pathlib import Path
from webapp.history import History
from webapp.profile_data import process_samples


class DashboardTests(unittest.TestCase):
    def test_missing_is_not_zero(self):
        self.assertEqual(process_samples({'backend_cpu_percent_1core':'NaN','backend_rss_mb':'0'}),{})
        self.assertEqual(process_samples({'dds_cpu_percent_1core':'0','dds_rss_mb':'22'}),
                         {'dds':dict(cpu=0,ram=22)})

    def test_archive_has_summary_and_process_samples(self):
        with tempfile.TemporaryDirectory() as d:
            history=History(d)
            folder=Path(d)/'sample'
            folder.mkdir()
            (folder/'summary.json').write_text('{}')
            (folder/'performance_summary.json').write_text(json.dumps({'rtf_mean':0.4}))
            (folder/'performance.csv').write_text('wall_elapsed_s,rtf,backend_cpu_percent_1core,backend_rss_mb\n1,0.4,12,100\n')
            self.assertEqual(history.list()[0]['performance']['rtf_mean'],0.4)
            self.assertEqual(history.detail('sample')['resources'][0]['groups']['backend']['ram'],100)
