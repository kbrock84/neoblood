"""Linux process-crash tests. Only the Blood process writes worker.db."""

from contextlib import ExitStack, closing
from pathlib import Path
from select import select
from signal import SIGKILL
from subprocess import PIPE, Popen, run
from tempfile import TemporaryDirectory
import sqlite3
import unittest


WORKER = Path(__file__).resolve().parent / ".blood" / "worker"
KEY = "run/node/visit-1/attempt-1"


class Recovery(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.provider = sqlite3.connect(self.root / "provider.db", isolation_level=None)
        self.addCleanup(self.provider.close)
        # Deliberately no unique key. Duplicate submissions would be billed twice.
        self.provider.execute("CREATE TABLE jobs(id TEXT, receipt TEXT)")

    def command(self, op, tick=0, gen=0, value="plan-a", barrier="normal"):
        return [WORKER, op, KEY, str(tick), str(gen), value, barrier]

    def expect(self, result, *args):
        p = run(self.command(*args), cwd=self.root, capture_output=True, text=True, timeout=5)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.strip(), result)

    def crash(self, barrier):
        with Popen(self.command("dispatch", barrier=barrier), cwd=self.root,
                   stdin=PIPE, stderr=PIPE, bufsize=0) as p:
            try:
                if barrier == "after":
                    self.assertTrue(select([p.stderr], [], [], 5)[0])
                    self.assertEqual(p.stderr.readline(), b"dispatch 1\n")
                    self.provider.execute("INSERT INTO jobs VALUES(?, 'bill-1')", (KEY,))
                self.assertTrue(select([p.stderr], [], [], 5)[0])
                self.assertEqual(p.stderr.readline(), b"waiting\n")
            finally:
                p.kill()
                self.assertEqual(p.wait(timeout=5), -SIGKILL)

    def verify(self, state, kinds, receipt=None):
        # Independent SQLite implementation. The Blood process has already exited.
        with closing(sqlite3.connect(f"file:{self.root}/worker.db?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            row = db.execute("SELECT state,receipt FROM task WHERE id=?", (KEY,)).fetchall()
            self.assertEqual(row, [(state, receipt)])
            log = db.execute("SELECT kind,gen FROM event ORDER BY seq").fetchall()
            self.assertEqual([f"{kind} {gen}" for kind, gen in log], kinds)

    def test_competing_claims(self):
        self.expect("start 0", "start")
        with ExitStack() as stack:
            processes = [
                stack.enter_context(Popen(self.command("dispatch"), cwd=self.root, stderr=PIPE, text=True))
                for _ in range(2)
            ]
            try:
                results = [p.communicate(timeout=5)[1].strip() for p in processes]
            finally:
                for p in processes:
                    if p.poll() is None:
                        p.kill()
            self.assertEqual([p.returncode for p in processes], [0, 0], results)
            self.assertCountEqual(results, ["dispatch 1", "rejected"])
        self.verify("pending", ["start 0", "dispatch 1"])

    def test_uncommitted_claim_disappears(self):
        self.expect("start 0", "start")
        self.crash("before")
        self.expect("existing", "start")
        self.expect("conflict", "start", 0, 0, "plan-b")
        self.expect("dispatch 1", "dispatch")
        self.verify("pending", ["start 0", "dispatch 1"])

    def test_acceptance_before_receipt(self):
        self.expect("start 0", "start")
        self.crash("after")
        self.expect("rejected", "dispatch", 1)
        self.expect("rejected", "inspect", 9)
        self.expect("rejected", "finish", 10, 1, "expired")
        self.expect("rejected", "dispatch", 10)
        self.expect("inspect 2", "inspect", 10)
        self.expect("rejected", "dispatch", 11)
        self.expect("rejected", "finish", 11, 1, "stale")
        jobs = self.provider.execute("SELECT receipt FROM jobs WHERE id=?", (KEY,)).fetchall()
        self.assertEqual(jobs, [("bill-1",)])
        receipt = jobs[0][0]
        self.expect("finish 2", "finish", 11, 2, receipt)
        self.expect("existing", "finish", 12, 2, receipt)
        self.expect("rejected", "finish", 12, 2, "different")
        self.expect("rejected", "dispatch", 25)
        self.verify("done", ["start 0", "dispatch 1", "inspect 2", "finish 2"], receipt)

    def test_unavailable_lookup_holds(self):
        self.expect("start 0", "start")
        self.crash("after")
        self.expect("rejected", "dispatch", 10)
        self.expect("inspect 2", "inspect", 10)
        self.expect("rejected", "dispatch", 11)
        self.expect("unknown 2", "unknown", 11, 2)
        self.expect("rejected", "inspect", 25)
        self.expect("rejected", "dispatch", 25)
        self.verify("unknown", ["start 0", "dispatch 1", "inspect 2", "unknown 2"])

    def test_cancel_before_claim(self):
        self.expect("start 0", "start")
        self.expect("cancel 0", "cancel")
        self.expect("rejected", "dispatch")
        self.verify("cancel_requested", ["start 0", "cancel 0"])

    def test_cancel_blocks_late_result(self):
        self.expect("start 0", "start")
        self.expect("dispatch 1", "dispatch")
        self.expect("cancel 1", "cancel")
        self.expect("rejected", "finish", 1, 1, "late")
        self.expect("rejected", "inspect", 10)
        self.verify("cancel_requested", ["start 0", "dispatch 1", "cancel 1"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
