"""Remove simulated camera sensors from installed model files; requires stopped simulation."""
import argparse
import datetime
import shutil
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

parser=argparse.ArgumentParser(description='Find camera sensors; use --apply only after stopping simulation. Original files are backed up.')
parser.add_argument('--apply',action='store_true')
args=parser.parse_args()
seen=set();count=0
for package in ['ardupilot_gazebo','ardupilot_gz_description']:
    result=subprocess.run(['ros2','pkg','prefix',package],capture_output=True,text=True)
    if result.returncode:continue
    folder=Path(result.stdout.strip())/'share'/package/'models'
    if not folder.exists():continue
    for item in folder.rglob('*.sdf'):
        path=item.resolve()
        if path in seen:continue
        seen.add(path)
        try:tree=ET.parse(path)
        except (ET.ParseError,OSError):continue
        removed=0
        for parent in tree.getroot().iter():
            for child in list(parent):
                if child.tag=='sensor' and child.get('type') in ('camera','depth_camera','rgbd_camera','thermal_camera'):
                    parent.remove(child);removed+=1
        if not removed:continue
        print(('APPLY' if args.apply else 'PREVIEW'),path,'sensors:',removed)
        if args.apply:
            backup=path.with_name(path.name+'.before-camera-off-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
            shutil.copy2(path,backup)
            tree.write(path,encoding='utf-8',xml_declaration=True)
            print('Backup:',backup)
        count+=removed
print('Total camera sensors:',count)
if not args.apply:print('Preview only. No model changed.')
