from datetime import date

import pytest

from finance.models import ExpenseCategory
from finance.tests.conftest import make_expense, make_sale  # noqa: F401
from harvest.tests.conftest import (  # noqa: F401
    agronomist,
    apple,
    cherry,
    fertilizer,
    fungicide,
    make_harvest,
    make_treatment,
    owner,
    plantings,
    plot,
    plot2,
    worker,
    worker2,
)


@pytest.fixture
def dataset(plantings, cherry, apple, worker, worker2, make_harvest, make_sale, make_expense):
    """Невеликий набір даних з відомими результатами звітів.

    Насадження: 0 — Регіна, 1 — Голден Делішес, 2 — Регіна (інша ділянка).

    Збори (кг × ставка = сума):
      2025-07-10  Регіна            100   × 8    = 800,00    (worker)
      2026-06-20  Регіна            50,5  × 8    = 404,00    (worker)
      2026-06-25  Регіна (діл. 2)   30    × 7,5  = 225,00    (worker2)
      2026-09-15  Голден Делішес    200   × 5    = 1000,00   (worker)
    Продажі (кг × ціна = виручка):
      2025-07-15  Регіна            90    × 40    = 3600,00
      2026-06-28  Регіна            60    × 50    = 3000,00
      2026-07-01  Регіна            20    × 45,55 = 911,00
      2026-09-20  Голден Делішес    150   × 12    = 1800,00
    Витрати: 2025-12-31 — 999,00; 2026-03-01 — 1000,00; 2026-05-01 — 2500,50.

    Прибутковість 2026:
      Голден Делішес: 1800,00 − 1000,00 = 800,00
      Регіна:         3911,00 − 629,00  = 3282,00
      Усього за сортами: 5711,00 − 1629,00 = 4082,00
      Прибуток за рік: 4082,00 − 3500,50 = 581,50
    """
    make_harvest(plantings[0], worker, date(2025, 7, 10), "100", "8")
    make_harvest(plantings[0], worker, date(2026, 6, 20), "50.5", "8")
    make_harvest(plantings[2], worker2, date(2026, 6, 25), "30", "7.5")
    make_harvest(plantings[1], worker, date(2026, 9, 15), "200", "5")
    make_sale(cherry, date(2025, 7, 15), "90", "40")
    make_sale(cherry, date(2026, 6, 28), "60", "50")
    make_sale(cherry, date(2026, 7, 1), "20", "45.55")
    make_sale(apple, date(2026, 9, 20), "150", "12")
    make_expense(date(2025, 12, 31), "999.00", ExpenseCategory.OTHER)
    make_expense(date(2026, 3, 1), "1000.00", ExpenseCategory.FUEL)
    make_expense(date(2026, 5, 1), "2500.50", ExpenseCategory.CHEMICALS)
