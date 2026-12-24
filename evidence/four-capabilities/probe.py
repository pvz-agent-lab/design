"""Bounded capability probes for v0.3.1 and 819562d on a private Linux test host."""
import gzip
import json
import os
from pathlib import Path
import tempfile

from live import ROOT, Client, check, daemon, position, reject, test_run, tile
from pvz_control.protocol import snapshot_hash
from pvz_control.trajectory import FrameRef, Recording
from pvz_control.trajectory.export_native import export_native


def exercise(api, state):
    root = api.create(42, scenario=ROOT / "tests/fixtures/scenarios/pool.json")
    sid, lease = root["session_id"], root["lease"]
    current = root
    folder = state / "sessions" / sid

    def write(op, *args):
        nonlocal current
        current = op(sid, *args, at=current["at"], lease=lease)
        return current

    def refusal(code, op, *args, **params):
        before = position(api.observe(sid))
        reject(code, op, *args, at=current["at"], lease=lease, **params)
        check(before == position(api.observe(sid)), "refusal changed the cursor or state")

    try:
        check(tile(api.observe(sid), 2, 1) == [(0, 300)], "expected pea")
        refusal("unknown_method", api.request, "commit.shovel", session=sid, row=2, col=1)
        refusal("no_pumpkin", api.shovel_shell, sid, 2, 1)
        check(tile(api.observe(sid), 2, 1) == [(0, 300)], "unexpected pea removal")
        print("ordinary pea remained after unknown_method / no_pumpkin", flush=True)
        cp = write(api.capture)["checkpoint"]
        end = write(api.advance, 500)
        events = [json.loads(x) for x in (folder / "events.jsonl").read_text().splitlines()]
        segment = events[-1]["native"]
        check(segment["executed_ticks"] == 500, "short advance")
        ref = FrameRef("audit", "s" + str(segment["seq"]), 234)
        with gzip.open(folder / segment["trace"]) as f:
            frames = [json.loads(x) for x in f]
        target = snapshot_hash(frames[233])
        projection = api.request("record.project", session=sid, id=end["request_id"], target=0)
        check(projection["frames"] == 500 and
              position(api.observe(sid)) == position(end), "projection moved cursor")
        refusal("invalid_params", api.request, "checkout", session=sid,
                frame_ref=vars(ref), fork_strategy="native_restore", fallback_policy="deny")
        refusal("checkpoint_missing", api.checkout, sid, "missing234")
        back = write(api.checkout, cp)
        check(back["state_hash"] == root["state_hash"], "wrong checkpoint")
        reject("stale_generation", api.advance, sid, 1, at=end["at"], lease=lease)
        replay = write(api.advance, 234)
        check(replay["state_hash"] == target, "replay mismatch")
        check(replay["boundary"]["tick"] == frames[233]["tick"], "wrong tick")
        print("manual replay matched frame 234 at tick", frames[233]["tick"], flush=True)
        write(api.plant, 1, 1, 2)
        check(tile(api.observe(sid), 1, 2) == [(0, 300)], "plant failed")
        refusal("no_pumpkin", api.shovel_shell, sid, 1, 2)
        write(api.release, cp)
        refusal("checkpoint_missing", api.checkout, sid, cp)
        write(api.advance, 1400)
        write(api.plant, 6, 2, 1)
        check(sorted(tile(api.observe(sid), 2, 1)) == [(0, 300), (30, 4000)], "layers")
        planted = current["boundary"]
        removed = write(api.shovel_shell, 2, 1)["boundary"]
        check(planted["tick"] == removed["tick"] and
              removed["state_version"] == planted["state_version"] + 1, "bad order")
        check(tile(api.observe(sid), 2, 1) == [(0, 300)], "core removed")
        print("same-tick shell removal preserved pea", flush=True)
    finally:
        api.close(sid, at=api.observe(sid)["at"], lease=lease)
    path = state / "sample.pvz"
    export_native(folder, path, record_id="audit")
    record = Recording.open(path)
    original, child = [record.branch(k) for k in record.branch_ids]
    check(record.frame(ref).tick == frames[233]["tick"], "wrong reader position")
    check(record.frame(original.tip).tick == end["boundary"]["tick"], "suffix lost")
    check(child.parent != ref and record.frame(child.parent).tick == root["boundary"]["tick"],
          "unexpected fork identity")
    check(child.coverage()["events"] == [], "recheck native event coverage")
    check(list(child.frames())[234].state == record.frame(ref).state, "reader mismatch")
    print("released handle, original suffix and replay branch readable, parent tick",
          record.frame(child.parent).tick, "native event channels", child.coverage()["events"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/var/tmp", prefix="pvz-four-") as tmp:
        state = Path(tmp) / "state"
        with test_run(state), daemon(Path(os.environ["GAME_ZIP"]), state) as sock, Client(sock) as api:
            exercise(api, state)
