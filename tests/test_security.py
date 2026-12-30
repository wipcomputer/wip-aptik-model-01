"""The API's guards (see server.py "Who may use the API"), without a browser.

Covers what the e2e test can't reach from this computer: a phone (another
address on the network) gets the token in the setup page only through the QR
link's ?t=, and device error text is cleaned before the panel shows it. Also,
against a running server: a locked panel refuses every change but unlocking,
no response may be framed by another site, and a restart forgets neither the
wrong-code lockout nor which signed unlocks were already used.
"""
import asyncio
import hashlib
import hmac
import sys
import time
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import socket  # noqa: E402

from aiohttp.test_utils import TestClient, TestServer, make_mocked_request  # noqa: E402

from wallvol.server import error_text, make_app  # noqa: E402
from wallvol.store import Store  # noqa: E402

LAN = "192.168.1.78"


def request(app, path, remote):
    transport = mock.Mock()
    transport.get_extra_info.side_effect = lambda k, d=None: (remote, 50000) if k == "peername" else d
    return make_mocked_request("GET", path, headers={"Host": f"{LAN}:8080"}, app=app, transport=transport)


async def run():
    app = make_app(Store(Path(tempfile.mkdtemp())), f"http://{LAN}:8080/setup", 8080, LAN, token="tok123")
    setup = next(r.handler for r in app.router.routes() if r.resource and r.resource.canonical == "/setup")
    has = lambda resp: 'name="wallvol-token" content="tok123"' in resp.text
    assert has(await setup(request(app, "/setup", "127.0.0.1"))), "this computer (loopback)"
    assert has(await setup(request(app, "/setup", LAN))), "this computer (its own LAN address)"
    assert not has(await setup(request(app, "/setup", "192.168.1.50"))), "a phone without the QR link"
    assert not has(await setup(request(app, "/setup?t=wrong", "192.168.1.50"))), "a wrong ?t="
    assert has(await setup(request(app, "/setup?panel=panel-1&t=tok123", "192.168.1.50"))), "the QR link"

    # --host with a specific address (no --lan): that address is an allowed host name
    hosts = lambda a: next(m for m in a.middlewares)  # noqa: E731
    app2 = make_app(Store(Path(tempfile.mkdtemp())), "http://192.168.1.5:8080/setup", 8080, None, token="t", host="192.168.1.5")
    ok = await hosts(app2)(make_mocked_request("GET", "/", headers={"Host": "192.168.1.5:8080"}, app=app2),
                          lambda r: asyncio.sleep(0, result="passed"))
    assert ok == "passed", ok
    bad = await hosts(app2)(make_mocked_request("GET", "/", headers={"Host": "evil.example:8080"}, app=app2),
                           lambda r: asyncio.sleep(0, result="passed"))
    assert bad.status == 421, bad

    text = error_text(RuntimeError("<img src=x onerror=alert(1)>\n\x07" + "x" * 500))
    assert "\n" not in text and "\x07" not in text and len(text) <= 160, text
    await locked_and_framed()
    await restarts_remember()
    print("test_security: ok (token only for this computer or the QR link; --host allowed; error text cleaned; "
          "a locked panel refuses changes; no framing; lockouts grow and survive a restart; no replayed unlock)")


async def locked_and_framed():
    """The lock is the server's, not only the page's (airplay-review, PR #7): a locked panel
    refuses volume, devices, knobs, names, setup, a reset, its removal and an unlock without
    the code; it still takes the code. Every response forbids framing by another site."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with mock.patch("wallvol.server.shutil.which", return_value=None):      # no Matter bridge in a unit test
        app = make_app(Store(Path(tempfile.mkdtemp())), f"http://127.0.0.1:{port}/setup", port, None, token="tok123")
        client = TestClient(TestServer(app, host="127.0.0.1", port=port))
        await client.start_server()
        try:
            h = {"X-Wallvol-Token": "tok123"}
            post = lambda path, body: client.post(path, json=body, headers=h)   # noqa: E731
            pid = (await (await client.get("/api/panels", headers=h)).json())["panels"][0]["id"]
            base = f"/api/panels/{pid}"
            assert (await post(f"{base}/set-code", {"code": "1234"})).status == 200
            assert (await post(f"{base}/lock", {"locked": True})).status == 200
            refused = [("volume", {"level": 50}), ("select", {"speaker": "x", "knob": 0}), ("knobs", {"count": 2}),
                       ("name", {"name": "x"}), ("reset", {}), ("lock", {"locked": False}), ("set-code", {"code": "9999"}),
                       ("setup/begin", {}), ("setup/finish", {"speaker": "x"}), ("auto-update", {"on": False})]
            for action, body in refused:
                r = await post(f"{base}/{action}", body)
                assert r.status == 423, (action, r.status)
            assert (await client.delete(base, json={}, headers=h)).status == 423, "removing a locked panel"
            assert (await post(f"{base}/lock", {"locked": True})).status == 200, "locking again is fine"
            for bad in ("not json", "[1, 2]"):
                r = await client.post(f"{base}/lock", data=bad, headers={**h, "Content-Type": "application/json"})
                assert r.status == 400, ("a bad body to lock on a locked panel", bad, r.status)
            assert (await post(f"{base}/screen", {})).status == 200, "the screen changes nothing"
            assert (await post(f"{base}/unlock-code", {"code": "0000"})).status == 403, "a wrong code is just wrong"
            assert (await post(f"{base}/unlock-code", {"code": "1234"})).status == 200, "the code unlocks it"
            assert (await post(f"{base}/volume", {"level": 50})).status != 423, "unlocked: no longer refused"
            for bad in ("not json", "[1, 2]", "{}"):
                r = await client.post(f"{base}/lock", data=bad, headers={**h, "Content-Type": "application/json"})
                assert r.status == 400, ("a bad body to lock an unlocked panel", bad, r.status)
            for path in ("/", "/api/panels", "/no-such-page"):
                r = await client.get(path, headers=h)
                assert r.headers.get("Content-Security-Policy") == "frame-ancestors 'self'", (path, r.headers)
                assert r.headers.get("X-Frame-Options") == "SAMEORIGIN", (path, r.headers)
        finally:
            await client.close()


async def serving(folder: Path):
    """A real server on a free port with its settings in folder (no Matter bridge)."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    store = Store(folder)
    no_bridge = mock.patch("wallvol.server.shutil.which", return_value=None)   # for the server's whole life
    no_bridge.start()
    app = make_app(store, f"http://127.0.0.1:{port}/setup", port, None, token="tok123")
    app.on_cleanup.append(lambda app: asyncio.sleep(0, result=no_bridge.stop()))
    client = TestClient(TestServer(app, host="127.0.0.1", port=port))
    await client.start_server()
    return client, store


async def restarts_remember():
    """Five wrong codes lock out for 30 s, the next lockout for 60 s, and a restart
    keeps both; a signed unlock used once is refused after a restart too
    (airplay-review's low batch: these lived only in memory)."""
    folder = Path(tempfile.mkdtemp())
    h = {"X-Wallvol-Token": "tok123"}
    client, store = await serving(folder)
    try:
        post = lambda path, body: client.post(path, json=body, headers=h)   # noqa: E731
        pid = (await (await client.get("/api/panels", headers=h)).json())["panels"][0]["id"]
        base = f"/api/panels/{pid}"
        key = store.unlock_key(pid)
        assert (await post(f"{base}/set-code", {"code": "1234"})).status == 200
        assert (await post(f"{base}/lock", {"locked": True})).status == 200
        for i in range(5):
            r = await post(f"{base}/unlock-code", {"code": "0000"})
        assert r.status == 403 and (await r.json())["wait"] == 30, await r.json()
        ts = int(time.time())
        signed = {"ts": ts, "nonce": "n-1", "sig": hmac.new(bytes.fromhex(key), f"{pid}|{ts}|n-1".encode(), hashlib.sha256).hexdigest()}
        assert (await post(f"{base}/unlock", signed)).status == 200, "a signed unlock"
        assert (await post(f"{base}/lock", {"locked": True})).status == 200
    finally:
        await client.close()

    client, store = await serving(folder)        # a restart
    try:
        post = lambda path, body: client.post(path, json=body, headers=h)   # noqa: E731
        assert (await post(f"{base}/unlock-code", {"code": "1234"})).status == 429, "still locked out after a restart"
        assert (await post(f"{base}/unlock", signed)).status == 403, "the same signed unlock, replayed after a restart"
        state = store.code_lockout(pid)
        store.set_code_lockout(pid, {**state, "until": 0.0})   # the 30 s pass
        for i in range(5):
            r = await post(f"{base}/unlock-code", {"code": "0000"})
        assert r.status == 403 and (await r.json())["wait"] == 60, ("the second lockout doubles", await r.json())
        store.set_code_lockout(pid, {**store.code_lockout(pid), "until": 0.0})
        assert (await post(f"{base}/unlock-code", {"code": "1234"})).status == 200, "the right code"
        assert store.code_lockout(pid)["strikes"] == 0, "the right code clears the lockouts"
    finally:
        await client.close()


asyncio.run(run())
