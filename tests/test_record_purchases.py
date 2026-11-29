# test_record_purchases.py

import pytest

from csv_inv_order.record_purchases import get_counts


class Order:
    def __init__(self, purchased_pkgs=None, purchased_units=None, qty=None):
        self.purchased_pkgs = purchased_pkgs
        self.purchased_units = purchased_units
        self.qty = qty

    def __repr__(self):
        return f"<Order: {self.purchased_pkgs=}, {self.purchased_units=}, {self.qty=}"

@pytest.mark.parametrize("order, result", [
    (Order(), {}),
    (Order(qty=0), {}),
    (Order(purchased_pkgs=0), {}),
    (Order(purchased_units=0), {}),
    (Order(purchased_pkgs=3, qty=2), {"num_pkgs": 3}),
    (Order(purchased_pkgs=2, qty=3), {"num_pkgs": 2}),
    (Order(purchased_pkgs=2), {"num_pkgs": 2}),
    (Order(qty=4), {"num_pkgs": 4}),
    (Order(purchased_units=20, qty=3), {"num_units": 20}),
    (Order(purchased_pkgs=2, purchased_units=20), {"num_pkgs": 2, "num_units": 20}),
])
def test_get_counts(order, result):
    assert get_counts(order) == result


# record_purchases_in_inventory: every order is checked before anything is changed

from datetime import date
from decimal import Decimal
from unittest.mock import Mock

from csv_app.action import ActionFailed
from csv_inv_order.database import Items, Products, Orders, Inventory
from csv_inv_order.record_purchases import record_purchases_in_inventory


@pytest.fixture
def tables():
    for t in (Orders, Inventory, Products, Items):
        t.clear()
    Items.insert(item="Eggs", unit="ea", perishable=True, supplier="Sams", supplier_id=1, skip_fk_check=True)
    Products.insert(item="Eggs", supplier="Sams", supplier_id=1, name="Eggs", price=Decimal("1.0"), pkg_size=24)
    Items.insert(item="Napkins", unit="ea", perishable=False)                # no product chosen
    yield
    for t in (Orders, Inventory, Products, Items):
        t.clear()

def snapshot():
    return ([(r.item, r.code, r.num_pkgs) for r in Inventory],
            [(p.item, p.location, p.price) for p in Products.values()],
            sorted(Orders.keys()))

def test_bad_order_changes_nothing(tables):
    Orders.insert(item="Eggs", qty=2, location="aisle 5", skip_fk_check=True)       # fine, sorts first
    Orders.insert(item="Napkins", qty=1, price=Decimal("3.00"), skip_fk_check=True) # price, but no product
    before = snapshot()
    step, app = Mock(name="step"), Mock(name="app")
    with pytest.raises(ActionFailed, match="Napkins: has location/price but no product"):
        record_purchases_in_inventory(step, app, date(2026, 12, 1))
    assert snapshot() == before                   # Eggs' purchase NOT recorded, Orders not cleared
    step.mark_run.assert_not_called()
    app.set_changed.assert_not_called()

def test_good_orders_recorded(tables):
    Orders.insert(item="Eggs", qty=2, location="aisle 5", price=Decimal("1.25"), skip_fk_check=True)
    Orders.insert(item="Napkins", qty=1, skip_fk_check=True)    # no location/price: product not needed
    step, app = Mock(name="step"), Mock(name="app")
    record_purchases_in_inventory(step, app, date(2026, 12, 1))
    assert [(r.item, r.code, r.num_pkgs) for r in Inventory] == [("Eggs", "purchased", 2),
                                                                  ("Napkins", "purchased", 1)]
    product = Products["Eggs", "Sams", 1]
    assert (product.location, product.price) == ("aisle 5", Decimal("1.25"))
    assert len(Orders) == 0
    step.mark_run.assert_called_once_with(app)
