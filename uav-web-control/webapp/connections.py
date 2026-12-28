"""Read-only discovery on the existing ROS thread, between experiments."""
import time


def full_name(namespace, name):
    return '/' + '/'.join(part for part in (namespace.strip('/'), name.strip('/')) if part)


def endpoint_names(endpoints):
    return sorted({full_name(e.node_namespace, e.node_name) for e in endpoints})


def discover(node):
    nodes = [{'name': full_name(ns, name)} for name, ns in node.get_node_names_and_namespaces()]
    topics = node.get_topic_names_and_types()
    rows = []
    for name, types in sorted(topics)[:100]:
        row = dict(name=name, types=types, publishers=None, subscribers=None)
        try:
            row.update(publishers=node.count_publishers(name), subscribers=node.count_subscribers(name))
            if hasattr(node, 'get_publishers_info_by_topic') and hasattr(node, 'get_subscriptions_info_by_topic'):
                send = endpoint_names(node.get_publishers_info_by_topic(name)) if row['publishers'] else []
                receive = endpoint_names(node.get_subscriptions_info_by_topic(name)) if row['subscribers'] else []
                row.update(senders=send, receivers=receive)
        except Exception:
            # A topic may disappear between enumeration and endpoint lookup.
            row['error'] = 'Chưa đọc được liên kết của luồng này.'
        rows.append(row)
    return dict(nodes=sorted(nodes,key=lambda v:v['name']),topics=rows,total_topics=len(topics),
                updated_wall=time.monotonic(),error=None)
