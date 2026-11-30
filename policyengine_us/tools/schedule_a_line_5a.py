"""Classify federal Schedule A line 5a as income taxes or general sales taxes."""

import numpy as np

from policyengine_core.model_api import add, where


def sales_tax_elected(tax_unit, period, unreported):
    """Follow a reported election, and use ``unreported`` where there is none."""
    election = tax_unit("state_and_local_tax_election", period)
    elections = election.possible_values
    return where(
        election == elections.NOT_REPORTED,
        unreported,
        election == elections.SALES_TAX,
    )


def va_sales_tax_elected(tax_unit, period):
    """Whether Virginia treats line 5a as general sales taxes.

    Without a reported election, line 5a holds sales tax only where it equals
    the sales tax and is closer to it than to the income tax, whether the
    formula (the larger of the two) or an input supplied it. Amounts are equal
    to the cent, or to the precision of the stored dollars where that is
    coarser. A tie or a supplied amount that matches neither is income tax.
    """
    line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
    income_tax = add(
        tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
    )
    sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
    distance_from_income_tax = np.abs(line_5a - income_tax)
    distance_from_sales_tax = np.abs(line_5a - sales_tax)
    tolerance = np.maximum(0.005, 2 * np.spacing(np.abs(line_5a)))
    return sales_tax_elected(
        tax_unit,
        period,
        (distance_from_sales_tax <= tolerance)
        & (distance_from_sales_tax < distance_from_income_tax),
    )
