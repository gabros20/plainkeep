"""W1 D1 envelope client used by the W2 isolated host probe."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


class BridgeClient:
    def __init__(self, port: int, timeout: float = 3.0):
        self.base = f"http://127.0.0.1:{port}"
        self.timeout = timeout

    def get(self, route: str):
        with urllib.request.urlopen(self.base + route, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def post(self, route: str, body: dict, timeout: float | None = None):
        req = urllib.request.Request(
            self.base + route,
            data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def read(self, path: str):
        return self.get("/read?path=" + urllib.parse.quote(path, safe="/"))

    def mutate_envelope(self, path: str, note: dict, owner: dict, find: str, replace: str, **extra):
        return {
            "request_id": str(uuid.uuid4()),
            "target": {"kind": "note", "id": note["id"], "path": path},
            "precondition": {
                "byte_sha256": note["byte_sha256"],
                "file_instance": note["file_instance"],
            },
            "semantic_revision": None,
            "owner": owner,
            "operation": {"kind": "replace_text", "find": find, "replace": replace},
            **extra,
        }

    def create_envelope(self, path: str, rid: str, initial_bytes: str, owner: dict, template_sha: str):
        return {
            "request_id": str(uuid.uuid4()),
            "target": {"kind": "path", "id": rid, "path": path},
            "precondition": {"byte_sha256": None, "file_instance": None, "absence": True},
            "semantic_revision": None,
            "owner": owner,
            "operation": {
                "kind": "create",
                "payload": {"initial_bytes": initial_bytes, "template_byte_sha256": template_sha},
            },
        }

    def wait_for_event(self, kind: str, request_id: str, timeout: float = 4.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            events = self.get("/events")["events"]
            for event in events:
                if event.get("kind") == kind and event.get("request_id") == request_id:
                    return event
            time.sleep(0.03)
        raise TimeoutError(f"missing {kind} event for {request_id}")
