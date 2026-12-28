# rows.py

import os
import math
import logging

from csv_app.row import *
from csv_app.load_save import Database, set_database_filename
from csv_app.action import Steps
from tui_app.table_screen import table_screen
from tui_app.tui import get_app


set_database_filename("inv-order.csv", os.path.dirname(__file__))   # $INV_ORDER overrides

logger = logging.getLogger('csv-inv-order.rows')

class Items(Row):
    columns = (
        Column("item", required=True),
        Column("unit", required=True),
        Bool_column("perishable", "perish", required=True),
        Column("supplier"),
        Column("supplier_id", "supp_id", parse=int),          #  Order    Consumed
        Column("num_per_meal", "#/meal", parse=float),        #  first    second
        Column("num_per_table", "#/table", parse=float),      #  second   third
        Column("num_per_serving", "#/serving", parse=float),  #  third    first
        Column("pkg_size", parse=int, calculated=True),
        Column("pkg_weight", parse=float, calculated=True),
    )
    primary_key = 'item'
    foreign_keys = "Products",

    row_popup_command_fns = "Inventory", "Products"

    def Inventory(self, app):
        logger.info(f"Items row({self.item=}, {app=}).Inventory method executed")
        return table_screen(Database.Inventory, app.screen, item=self.item)

    def Products(self, app):
        logger.info(f"Items row({self.item=}, {app=}).Products method executed")
        return table_screen(Database.Products, app.screen, note=self, item=self.item)

    @property
    def product(self):
        if self.supplier is None or self.supplier_id is None:
            return None
        return Database.Products[self.item, self.supplier, self.supplier_id]

    @property
    def pkg_size(self):
        if self.product is None:
            return None
        return self.product.pkg_size

    @property
    def pkg_weight(self):
        if self.product is None:
            return None
        return self.product.pkg_weight

    def in_stock(self, verbose=False):
        r'''Return units, uncertainty.

        Does not constrain units to be >= 0.
        '''
        units = 0
        uncertainty = 0
        for inv in Database.Inventory.values():
            if inv.item == self.item:
                match inv.code:
                    case "count":
                        units = inv.checked_total_units()
                        uncertainty = inv.uncertainty
                    case "purchased":  # exact count
                        units += inv.checked_total_units()
                    case "used":       # may be exact count
                        units -= inv.checked_total_units()
                        uncertainty += inv.uncertainty
                    case "consumed":   # estimate
                        units -= inv.checked_total_units()
                        uncertainty += inv.uncertainty
                    case "estimate":   # includes uncertainty
                        units = inv.checked_total_units()
                        uncertainty = inv.uncertainty
                    case _:
                        raise AssertionError(f"Item({self.item}).in_stock: unknown Inventory.code={inv.code}")
        return units, uncertainty

    def calc_needed(self, num_servings, num_tables):
        r'''Calculates total needed, in units, to cover num_servings.

        Goes in this order:
            num_per_meal
            num_per_table * num_tables
            num_per_serving * num_servings

        Does not subtract inventory.
        '''
        needed = 0
        if self.num_per_meal:
            needed = self.num_per_meal
        elif self.num_per_table:
            needed = self.num_per_table * num_tables
        elif self.num_per_serving:
            needed = self.num_per_serving * num_servings
        return round(needed)

    def consumed(self, num_served, num_tables, verbose=False):
        r'''Returns the number of units consumed at a single breakfast.
        '''
        if self.num_per_serving is not None:
            ans = self.num_per_serving * num_served
            if verbose:
                print(f"{self.item}.consumed: num_per_serving={self.num_per_serving}, {num_served=}, {ans=}")
        elif self.num_per_meal is not None:
            ans = self.num_per_meal
            if verbose:
                print(f"{self.item}.consumed: num_per_meal={self.num_per_meal}, {ans=}")
        elif self.num_per_table is not None:
            ans = self.num_per_table * num_tables
            if verbose:
                print(f"{self.item}.consumed: num_per_table={self.num_per_table}, {num_tables=}, {ans=}")
        else:
            ans = 0
            if verbose:
                print(f"{self.item}.consumed: no consumption set, {ans=}")
        return round(ans)

class Name_column(Column):
    chosen_attr_pair = 0x02

    def column_attr_pair(self, row):
        if not hasattr(row, "item"):
            return None
        if row.chosen:
            return self.chosen_attr_pair
        return None

def get_items_keys():
    return list(Database.Items.keys())

class Products(Row):
    columns = (
        Column("item", required=True, min_width=13, selection_fn=get_items_keys),
        Column("supplier", required=True),
        Column("supplier_id", "id", parse=int, default=1),   # a key: editable only on Create
        Name_column("name", required=True, min_width=26, edit_width=200),
        Column("item_num"),
        Column("location"),
        Column("price", parse=decimal, required=True),
        Column("pkg_size", "pkg_sz", parse=int),
        Column("pkg_weight", "pkg_wgt", parse=float),
        Column("note", min_width=10, edit_width=100),
        Column("unit", calculated=True, min_width=5),
        Column("price_per_unit", "$/un", parse=float, calculated=True),
        Column("oz_per_unit", "oz/un", parse=float, calculated=True),
    )
    primary_keys = "item", "supplier", "supplier_id"
    foreign_keys = "Items",

    @property
    def row_popup_commands_end(self):
        if self.chosen:
            return 'Cancel',
        return 'Delete', 'Cancel'

    @property
    def row_popup_command_fns(self):
        if get_app().screen.note is not None:
            return ("Select",)
        else:
            return ()

    @property
    def chosen(self):
        item = Database.Items[self.item]
        return item.supplier == self.supplier and item.supplier_id == self.supplier_id

    def Select(self, app):
        logger.info(f"Products row({self.item=}, {self.supplier=}, {self.supplier_id=}).Select method executed")
        row = app.screen.note   # either an Item or Order
        if row.supplier != self.supplier or row.supplier_id != self.supplier_id:
            row.supplier = self.supplier
            row.supplier_id = self.supplier_id
            app.set_changed()
            return 'REFRESH'
        return None

    @property
    def unit(self):
        return Database.Items[self.item].unit

    @property
    def price_per_unit(self):
        if self.pkg_size is None:
            return None
        return round(self.price / self.pkg_size, 2)

    @property
    def oz_per_unit(self):
        if self.pkg_weight is None or self.pkg_size is None:
            return None
        return round(self.pkg_weight / self.pkg_size, 2)

class Inventory(Row):
    columns = (
        Date_column("date", required=True),
        Column("code",
               choices=(
                   "count",
                   "purchased", # exact count
                   "used",      # exact count
                   "consumed",  # estimate
                   "estimate",  # includes uncertainty
               ),
               required=True),
        Column("item", required=True, selection_fn=get_items_keys),
        Column("num_pkgs", parse=float, default=0),
        Column("num_units", parse=float, default=0),
        Column("uncertainty", parse=int, default=0),
        Column("pkg_size", parse=int, calculated=True),
        Column("total_units", parse=int, calculated=True),
    )
    foreign_keys = "Items",

    table_popup_commands_end = 'Print',

    @property
    def pkg_size(self):
        return Database.Items[self.item].pkg_size

    @property
    def total_units(self):
        r'''None if num_pkgs is set but the item has no chosen product (so no pkg_size).'''
        if not self.num_pkgs:
            return round(self.num_units)
        pkg_size = self.pkg_size
        if pkg_size is None:
            return None
        return round(self.num_pkgs * pkg_size + self.num_units)

    def checked_total_units(self):
        r'''total_units, for calculations: raises ValueError (naming the row) when it can't be computed.'''
        ans = self.total_units
        if ans is None:
            raise ValueError(f"Inventory({self.date:%b %d, %y}, {self.item}, {self.code}): "
                             f"{self.num_pkgs=} but Items[{self.item!r}] has no product/pkg_size")
        return ans

class Months(Row):
    columns = (
        Column("month", "mth", parse=int, required=True),
        Column("year", parse=int, required=True),
        Column("month_str", "mth_str", calculated=True),
        Column("served_fudge", "srvFG", parse=float),
        Column("consumed_fudge", "cnsFG", parse=float),
        Column("table_size", "tbl_sz", parse=int, default=8),
        Column("meals_planned", "ml_pln", parse=int, calculated=True),
        Column("num_tables", "#tbl", parse=int, calculated=True),
        Column("avg_staff_at_breakfast", "AVstf", parse=int, calculated=True),
        Column("avg_tickets_claimed", "AVtkt", parse=int, calculated=True),
        Column("avg_meals_served", "AVml", parse=int, calculated=True),
        Column("PO_index", "POidx", parse=int),
        Column("num_at_meeting", "#mtg", parse=int),
        Column("staff_at_breakfast", "#bf", parse=int),
        Column("tickets_claimed", "tkts", parse=int),
        Column("meals_served", "ml_srv", parse=int, calculated=True),
        Date_column("meeting_date", "mtg_date", calculated=True),
        Date_column("breakfast_date", "bf_date", calculated=True),
        Column("po_num", "PO#", calculated=True),
    )
   #hidden = frozenset(("month_str", "meeting_date", "breakfast_date"))
    primary_keys = "year", "month"

    table_popup_commands_end = 'Print',
    row_popup_command_fns = "Inventory",

    def Inventory(self, app):
        logger.info(f"Months row({self.month=}, {self.year=}).Inventory method executed")
        start_date = date(self.year, self.month, 1)
        yr2, mth2 = Database.Months.inc_month(self.year, self.month)
        end_date = date(yr2, mth2, 1)
        return table_screen(Database.Inventory, app.screen, date__ge=start_date, date__lt=end_date)

    @property
    def month_str(self):
        return f"{abbr_month(self.month)} '{str(self.year)[2:]}"

    @property
    def prev_month(self):
        r'''returns (year, month)
        '''
        if self.month == 1:
            return self.year - 1, 12
        return self.year, self.month - 1

    @property
    def meals_served(self):
        if self.staff_at_breakfast is None or self.tickets_claimed is None:
            return None
        return self.staff_at_breakfast + self.tickets_claimed

    @property
    def meeting_date(self):
        return self.nth_day(1, TUESDAY)

    @property
    def breakfast_date(self):
        return self.nth_day(2, SATURDAY)

    def nth_day(self, n, day):
        firstday = date(self.year, self.month, 1).weekday()
        days_to_day = day - firstday
        if days_to_day >= 0:
            ans = date(self.year, self.month, days_to_day + 1 + 7 * (n - 1))
        else:
            ans = date(self.year, self.month, days_to_day + 8 + 7 * (n - 1))
        return ans

    @property
    def avg_staff_at_breakfast(self):
        return Database.Months.avg_staff_at_breakfast(self.month)

    @property
    def avg_tickets_claimed(self):
        return Database.Months.avg_tickets_claimed(self.month)

    @property
    def avg_meals_served(self):
        return Database.Months.avg_meals_served(self.month)

    def meals_fudged(self, served_fudge):
        avg_staff = self.avg_staff_at_breakfast
        avg_tickets = self.avg_tickets_claimed
        if avg_staff is None or avg_tickets is None or served_fudge is None:
            return None
        return round(avg_staff + avg_tickets * served_fudge)

    @property
    def meals_planned(self):
        return self.meals_fudged(self.served_fudge)

    @property
    def num_tables(self):
        r'''Factoring in served_fudge on avg_tickets_claimed.
        '''
        avg_tickets = self.avg_tickets_claimed
        if avg_tickets is None or self.served_fudge is None:
            return None
        return int(math.ceil(avg_tickets * self.served_fudge / self.table_size))

    @property
    def po_num(self):
        r'''Last PO number generated (as a str).
        '''
        if self.PO_index is None:
            return None
        bf_date = self.breakfast_date
        return f"{str(bf_date.year)[2:]}{bf_date.month:02}{self.PO_index}"

class Inv_checklist(Row):
    columns = (
        Column("item", required=True, selection_fn=get_items_keys),
        Column("unit", calculated=True),
        Column("pkg_size", parse=int, calculated=True),
        Column("num_pkgs", parse=float),
        Column("num_units", parse=float),
    )
    primary_key = 'item'
    foreign_keys = "Items",

    row_popup_commands_end = 'Delete', 'Cancel'

    @property
    def item_row(self):
        return Database.Items[self.item]

    @property
    def unit(self):
        return self.item_row.unit

    @property
    def pkg_size(self):
        return self.item_row.product.pkg_size

class Orders(Row):
    columns = (
        Column("item", required=True, selection_fn=get_items_keys),
        Column("qty", parse=int),             # None if no P.O. was created, and purchased_units used.
        Column("supplier"),
        Column("supplier_id", parse=int),
        Column("purchased_pkgs", parse=int),  # if None, defaults to qty
        Column("purchased_units", parse=int), # added to purchased_pkgs
        Column("location"),                   # updates Products if not None
        Column("price", parse=decimal),       # updates Products if not None
       #Column("product", calculated=True),
       #Column("order_supplier", calculated=True),
    )
    primary_key = 'item'
    foreign_keys = "Items", "Products"

    row_popup_command_fns = "Products",
    row_popup_commands_end = 'Delete', 'Cancel'

    def Products(self, app):
        logger.info(f"Orders row({self.item=}).Products method executed")
        return table_screen(Database.Products, app.screen, note=self, item=self.item)

    @property
    def item_row(self):
        return Database.Items[self.item]

    @property
    def product(self):
        if self.supplier is None or self.supplier_id is None:
            return self.item_row.product
        return Database.Products[self.item, self.supplier, self.supplier_id]

    @property
    def order_supplier(self):
        if self.supplier is None:
            return self.item_row.supplier
        return self.supplier

class Month_stats(Row):
    columns = (
        Column("month", parse=int, required=True),
        Column("next_month", "nxt_mth", parse=int, can_edit=False),
        Column("avg_served1", "AVsrv1", parse=int, required=True, can_edit=False),
        Column("avg_served2", "AVsrv2", parse=int, can_edit=False),
        Column("served_fudge", "srvFG", parse=float, required=True, can_edit=False),
        Column("meals_planned1", "ml_pln1", parse=int, required=True, can_edit=False),
        Column("meals_planned2", "ml_pln2", parse=int, can_edit=False),
        Column("num_tables1", "#tbl1", parse=int, required=True, can_edit=False),
        Column("num_tables2", "#tbl2", parse=int, can_edit=False),
        Column("table_size", "tbl_sz", parse=int, required=True, can_edit=False),
        Column("consumed_fudge", "cnsFG", parse=float, required=True, can_edit=False),
    )
    primary_key = 'month'

class Order_stats(Row):
    columns = (
        Column("item", required=True),
        Column("unit", required=True, can_edit=False),
        Column("pkg_size", "pkg_sz", parse=int, required=True, can_edit=False),
        Bool_column("perishable", "perish", required=True, can_edit=False),
        Column("inv_units", "inv", parse=int, required=True, can_edit=False),
        Column("uncertainty", "uncert", parse=int, required=True, can_edit=False),
        Column("min_needed1", "need1", parse=int, required=True, can_edit=False),
        Column("min1", parse=int, can_edit=False),
        Column("max1", parse=int, can_edit=False),
        Column("consumed1", "cons1", parse=int, can_edit=False),
        Column("min_next", "next", parse=int, can_edit=False),
        Column("min_needed2", "need2", parse=int, can_edit=False),
        Column("min2", parse=int, can_edit=False),
        Column("max2", parse=int, can_edit=False),
        Column("order", parse=int, required=True, can_edit=False),
        Bool_column("chk_inventory", "chk", required=True, can_edit=False),
    )
    primary_key = 'item'

class Notify(Row):
    columns = (
        Column("step", default=""),                              # step number, e.g., "1.A"
        Column("date", required=True),
        Date_column("last_sent"),                                # set by email program
        Column("email_addrs", min_width=20, required=True),      # space separated
        Column("subject", min_width=30, required=True),
        Column("message", min_width=40, required=True),
    )
    primary_keys = 'step', 'date'
   #foreign_keys = "Steps",

# These must be in logical order based on what has to be defined first
Rows = (Months, Inv_checklist, Orders, Items, Products, Inventory, Month_stats, Order_stats, Steps, Notify,
       )


__all__ = "Decimal decimal date datetime timedelta abbr_month Rows".split()


def run():
    create_database_py(Rows)

