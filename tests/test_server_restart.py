"""The editor can be restarted right after it was stopped (found by the Linux AppImage smoke test).

Without SO_REUSEADDR a Linux server cannot bind its port again while the old connections sit in TIME_WAIT, so a quick
restart said "port in use". Windows is the opposite: there SO_REUSEADDR would let a second copy share the port.
"""
import http.client
import os
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tool"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tool", "gui"))

import server  # noqa: E402


def test_reuse_address_follows_the_operating_system():
    assert server.Srv.allow_reuse_address == (os.name != "nt")


@pytest.mark.skipif(os.name == "nt", reason="Windows deliberately refuses a second bind (an old copy must not keep answering)")
def test_port_can_be_bound_again_right_after_a_connection_closed():
    first = server.Srv(("127.0.0.1", 0), server.H)
    port = first.server_address[1]
    th = threading.Thread(target=first.serve_forever, daemon=True)
    th.start()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", "/api/paths")
    c.getresponse().read()
    c.close()
    first.shutdown(); first.server_close(); th.join(timeout=5)
    second = server.Srv(("127.0.0.1", port), server.H)     # raised "Address already in use" before the fix
    second.server_close()
