"""Testing strategy with the standard library: unit tests, test doubles (stub/fake/mock/spy), mocking at the BOUNDARY, and what
coverage can and can't tell you. The same ideas in pytest syntax live in test_orders_pytest.py (needs `pip install pytest`).

Pyramid: many fast unit tests (pure logic) > some integration tests (real DB/HTTP app in-process) > few end-to-end tests (whole system).
Test BEHAVIOUR through the public interface, mock only what you don't own or what is slow/non-deterministic (network, clock, randomness, payments).
Run:  python testing_with_unittest_and_mocks.py   (stdlib only; prints a test report)
"""

import sqlite3
import unittest
from dataclasses import dataclass
from datetime import datetime, timezone
from unittest import mock


# ---------- code under test ----------
def apply_discount(total_cents: int, code: str | None) -> int:
    """Pure function: easiest thing to test (no I/O, no clock)."""
    rules = {"SAVE10": 10, "VIP20": 20}
    if code is None:
        return total_cents
    if code not in rules:
        raise ValueError(f"unknown code {code!r}")
    return total_cents - total_cents * rules[code] // 100


@dataclass
class Order:
    id: int
    total_cents: int
    status: str = "new"


class OrderRepo:
    """Real implementation: talks to a DB (here sqlite in memory)."""
    def __init__(self, conn):
        self.conn = conn
        conn.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, total_cents INT, status TEXT)")
    def add(self, o: Order):
        self.conn.execute("INSERT INTO orders VALUES (?,?,?)", (o.id, o.total_cents, o.status))
    def get(self, oid):
        r = self.conn.execute("SELECT id,total_cents,status FROM orders WHERE id=?", (oid,)).fetchone()
        return Order(*r) if r else None
    def save(self, o):
        self.conn.execute("UPDATE orders SET status=?, total_cents=? WHERE id=?", (o.status, o.total_cents, o.id))


class PaymentError(Exception):
    pass


class CheckoutService:
    """Dependencies are INJECTED (repo, gateway, clock) so tests can swap them: the main design lesson of testing."""
    def __init__(self, repo, gateway, clock=lambda: datetime.now(timezone.utc)):
        self.repo, self.gateway, self.clock = repo, gateway, clock
    def checkout(self, order_id, code=None):
        order = self.repo.get(order_id)
        if order is None:
            raise LookupError("no such order")
        if order.status == "paid":
            return order                              # idempotent: paying twice does not charge twice
        order.total_cents = apply_discount(order.total_cents, code)
        try:
            self.gateway.charge(order.total_cents, f"order-{order.id}")
        except PaymentError:
            order.status = "failed"
            self.repo.save(order)
            raise
        order.status = "paid"
        self.repo.save(order)
        return order


# ---------- tests ----------
class UnitTests(unittest.TestCase):
    """UNIT: pure logic, microseconds, no setup. Cover the edges: zero, None, invalid, rounding."""
    def test_no_code_means_no_discount(self):
        self.assertEqual(apply_discount(1000, None), 1000)
    def test_percentage(self):
        self.assertEqual(apply_discount(1000, "SAVE10"), 900)
    def test_rounds_down_in_integer_cents(self):
        self.assertEqual(apply_discount(999, "SAVE10"), 999 - 99)
    def test_unknown_code_raises(self):
        with self.assertRaisesRegex(ValueError, "unknown code"):
            apply_discount(1000, "NOPE")
    def test_subtests_parametrize(self):                # unittest's version of pytest.mark.parametrize
        for total, code, expected in [(0, "VIP20", 0), (100, "VIP20", 80), (5, "SAVE10", 5)]:
            with self.subTest(total=total, code=code):
                self.assertEqual(apply_discount(total, code), expected)


class FakeGateway:
    """FAKE: a simple working in-memory stand-in (state you can assert on). Better than a mock when behaviour matters."""
    def __init__(self, fail=False):
        self.charges, self.fail = [], fail
    def charge(self, cents, key):
        if self.fail:
            raise PaymentError("card declined")
        self.charges.append((cents, key))


class IntegrationTests(unittest.TestCase):
    """INTEGRATION: real repo + real SQL (in-memory sqlite) + fake gateway. Slower, catches wiring and SQL mistakes."""
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.repo = OrderRepo(self.conn)                 # fresh state per test = no order-dependent tests
        self.repo.add(Order(1, 1000))
        self.gateway = FakeGateway()
        self.svc = CheckoutService(self.repo, self.gateway)
    def tearDown(self):
        self.conn.close()
    def test_checkout_charges_discounted_amount_and_marks_paid(self):
        o = self.svc.checkout(1, "SAVE10")
        self.assertEqual((o.status, self.repo.get(1).status), ("paid", "paid"))      # state persisted, not just returned
        self.assertEqual(self.gateway.charges, [(900, "order-1")])
    def test_paying_twice_charges_once(self):
        self.svc.checkout(1); self.svc.checkout(1)
        self.assertEqual(len(self.gateway.charges), 1)
    def test_declined_card_marks_failed_and_reraises(self):
        svc = CheckoutService(self.repo, FakeGateway(fail=True))
        with self.assertRaises(PaymentError):
            svc.checkout(1)
        self.assertEqual(self.repo.get(1).status, "failed")
    def test_missing_order(self):
        with self.assertRaises(LookupError):
            self.svc.checkout(404)


class MockTests(unittest.TestCase):
    """MOCKS: assert on INTERACTIONS at a boundary you don't own (an HTTP payment API). Use sparingly: mocking your own internals
    couples tests to implementation, so refactors break them even when behaviour is unchanged."""
    def test_gateway_called_with_expected_args(self):
        repo = mock.Mock()
        repo.get.return_value = Order(7, 2000)
        gateway = mock.Mock()
        CheckoutService(repo, gateway).checkout(7, "VIP20")
        gateway.charge.assert_called_once_with(1600, "order-7")
        repo.save.assert_called_once()
    def test_mock_can_simulate_failure_modes_that_are_hard_to_trigger(self):
        gateway = mock.Mock()
        gateway.charge.side_effect = PaymentError("timeout")
        repo = mock.Mock(); repo.get.return_value = Order(8, 100)
        with self.assertRaises(PaymentError):
            CheckoutService(repo, gateway).checkout(8)
        self.assertEqual(repo.save.call_args.args[0].status, "failed")
    def test_patch_replaces_a_dependency_where_it_is_USED(self):
        # patch the name in the module that looks it up (here: this module's `apply_discount`), not where it was defined
        with mock.patch(f"{__name__}.apply_discount", return_value=1) as fake:
            repo = mock.Mock(); repo.get.return_value = Order(9, 500)
            gw = FakeGateway()
            CheckoutService(repo, gw).checkout(9, "SAVE10")
        fake.assert_called_once_with(500, "SAVE10")
        self.assertEqual(gw.charges, [(1, "order-9")])
    def test_inject_the_clock_instead_of_mocking_datetime(self):
        fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
        svc = CheckoutService(mock.Mock(), mock.Mock(), clock=lambda: fixed)
        self.assertEqual(svc.clock(), fixed)             # deterministic time: no flaky 'passes except at midnight' tests


class FlakyAntiPatterns(unittest.TestCase):
    """What NOT to do, shown as skipped tests with the reason."""
    @unittest.skip("sleeps/real network/shared global state/random without a seed/order-dependence = flaky. Inject, fake, isolate, seed.")
    def test_flaky_example(self):
        pass


if __name__ == "__main__":
    print("Running unit + integration + mock tests ...\n")
    suite = unittest.defaultTestLoader.loadTestsFromModule(__import__("__main__"))
    result = unittest.TextTestRunner(verbosity=2, stream=__import__("sys").stdout).run(suite)
    print(f"\nran {result.testsRun}: failures {len(result.failures)}, errors {len(result.errors)}, skipped {len(result.skipped)}")

    print("""
Test strategy cheat sheet
  pyramid        many unit (ms) > some integration (real DB, in-process app) > few e2e (browser/full stack, slow, flaky)
  what to test   behaviour at the public interface; edges (empty, zero, None, huge, duplicate, unauthorised); failure paths; regressions (write the failing test FIRST)
  doubles        dummy (placeholder) | stub (canned answers) | fake (working simplified impl) | mock (verifies calls) | spy (real + records)
  mock rules     mock boundaries you don't own; prefer fakes for things you do; patch where the name is USED; don't assert on private calls
  isolation      fresh state per test (setUp/fixtures, in-memory or transaction-rollback DB); no test depends on another; no real network/clock/randomness
  coverage       tells you what is NOT tested, never that code is correct. 100% with weak assertions is worthless; use it as a smell detector
  flaky tests    quarantine and fix the same day: causes = time, ordering, shared state, async races, network, unseeded randomness
  TDD            red (failing test) -> green (simplest code) -> refactor. Great for logic and bug fixes, optional for exploratory code
  APIs           FastAPI: TestClient + dependency_overrides to swap the DB/auth/LLM client (see 01-backend/02-fastapi)
  AI features    unit-test the plumbing with a fake LLM client; evaluate model output quality with an eval dataset (02-ai-engineering/04-evaluation)""")
