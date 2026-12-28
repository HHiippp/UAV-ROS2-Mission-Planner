"""Interface preview only: no ROS owner, no flight commands."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from webapp.app import create_app
from webapp.manager import Manager
class PreviewManager(Manager):
    def start(self): pass
    def stop(self): pass
with tempfile.TemporaryDirectory() as output:
    app=create_app(PreviewManager(output),output)
    uvicorn.run(app,host='0.0.0.0',port=4173,log_level='warning')
