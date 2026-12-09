"""The same testing ideas in pytest style (plain `assert`, fixtures, parametrize, tmp_path, monkeypatch, raises).

Needs:  pip install pytest
Run:    pytest -v test_orders_pytest.py          (useful flags: -x stop at first failure | -k name | --lf last failed | --pdb | -q)
"""

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from testing_with_unittest_and_mocks import CheckoutService, FakeGateway, Order, OrderRepo, PaymentError, apply_discount  # noqa: E402


@pytest.mark.parametrize("total,code,expected", [
    (1000, None, 1000),
    (1000, "SAVE10", 900),
    (100, "VIP20", 80),
    (0, "VIP20", 0),
    (5, "SAVE10", 5),
])
def test_apply_discount(total, code, expected):                   # one function, many cases, each reported separately
    assert apply_discount(total, code) == expected


def test_unknown_code_raises():
    with pytest.raises(ValueError, match="unknown code"):
        apply_discount(1000, "NOPE")


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")                               # fixtures = reusable setup/teardown, injected by argument name
    yield c
    c.close()


@pytest.fixture
def repo(conn):
    r = OrderRepo(conn)
    r.add(Order(1, 1000))
    return r


@pytest.fixture
def gateway():
    return FakeGateway()


def test_checkout_marks_paid_and_charges_once(repo, gateway):
    svc = CheckoutService(repo, gateway)
    svc.checkout(1, "SAVE10"); svc.checkout(1, "SAVE10")
    assert repo.get(1).status == "paid"
    assert gateway.charges == [(900, "order-1")]


def test_declined_card_marks_failed(repo):
    with pytest.raises(PaymentError):
        CheckoutService(repo, FakeGateway(fail=True)).checkout(1)
    assert repo.get(1).status == "failed"


def test_env_and_files_without_touching_the_real_ones(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "test")                        # restored automatically after the test
    cfg = tmp_path / "config.txt"                                 # unique temp dir per test
    cfg.write_text("mode=test")
    import os
    assert os.environ["APP_MODE"] == "test" and cfg.read_text() == "mode=test"


@pytest.mark.xfail(reason="documents a known bug: negative totals are not rejected yet", strict=True)
def test_negative_total_should_be_rejected():
    with pytest.raises(ValueError):
        apply_discount(-100, "SAVE10")
