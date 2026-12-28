"""Read historical process samples without treating missing measurements as zero."""
from math import isfinite

GROUPS = ('backend','gazebo','ardupilot','rviz','dds','bridge')


def numeric(value):
    try:
        n = float(value)
        return n if isfinite(n) else None
    except (ValueError, TypeError):
        return None


def process_samples(row):
    groups = {}
    for key in GROUPS:
        cpu = numeric(row.get(key+'_cpu_percent_1core'))
        rss = numeric(row.get(key+'_rss_mb'))
        if cpu is not None or (rss is not None and rss > 0):
            groups[key] = dict(cpu=cpu, ram=rss)
    return groups
