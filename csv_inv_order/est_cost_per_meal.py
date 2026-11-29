# est_cost_per_meal.py

r'''
Reports the avg cost per meal served.

Adds up cost_per_meal (units_consumed * price_per_unit) / avg_tickets_claimed for each item in Items.

Displays the sum.  This includes the cost of feeding staff served divided by tickets_claimed.

Does not include 50/50.
'''


from statistics import mean
import curses
import logging

from csv_app.action import ActionFailed
from .database import *


logger = logging.getLogger('csv-inv-order.est_cost_per_meal')

def est_cost_per_meal(step, app):
    def avg_over_months(avg_fn, what):
        # months with no history give None: average over the ones that have it
        avgs = [avg for avg in (avg_fn(mth) for mth in (1,2,3,4,11,12)) if avg is not None]
        if not avgs:
            raise ActionFailed(f"est_cost_per_meal: no Months history for {what}")
        return mean(avgs)

    avg_meals_served = avg_over_months(Months.avg_meals_served, "meals_served")
    avg_tickets_claimed = avg_over_months(Months.avg_tickets_claimed, "tickets_claimed")
    table_size = Months.last_month().table_size

    if table_size is None or not (4 <= table_size <= 12):
        raise ActionFailed(f"{table_size=} must be 4-12")
    if not avg_meals_served or not avg_tickets_claimed:
        raise ActionFailed(f"est_cost_per_meal: {avg_meals_served=}, {avg_tickets_claimed=} must be > 0")

    avg_num_tables = avg_tickets_claimed / table_size

    logger.info(f"est_cost_per_meal: {avg_meals_served=}, {avg_tickets_claimed=}, "\
                f"{avg_num_tables=:.2f}, {table_size=}")

    cost_per_meal = 0
    unpriced = []           # items with no chosen product (or no pkg_size): can't price them
    for item in Items.values():
        product = item.product
        price_per_unit = None if product is None else product.price_per_unit
        if price_per_unit is None:
            unpriced.append(item.item)
            continue
        cost_per_meal += item.consumed(avg_meals_served, avg_num_tables) * float(price_per_unit)
    if unpriced:
        logger.info(f"est_cost_per_meal: skipped {len(unpriced)} items with no price_per_unit: {unpriced}")

    cost_per_meals_served = cost_per_meal / avg_meals_served
    cost_per_tickets_claimed = cost_per_meal / avg_tickets_claimed
    screen = app.screen
    skipped = f" ({len(unpriced)} unpriced items skipped)" if unpriced else ""
    screen.show_message(f"Est cost per meal served {cost_per_meals_served:.2f}, "
                        f"per tickets claimed {cost_per_tickets_claimed:.2f}{skipped}",
                        curses.color_pair(screen.default_pair))
    return None
