"""Classify federal Schedule A line 5a as income taxes or general sales taxes."""

import numpy as np

from policyengine_core.model_api import add, max_, where


def sales_tax_elected(tax_unit, period, unreported):
    """Follow a reported election, and use ``unreported`` where there is none."""
    election = tax_unit("state_and_local_tax_election", period)
    elections = election.possible_values
    return where(
        election == elections.NOT_REPORTED,
        unreported,
        election == elections.SALES_TAX,
    )


def line_5a_sales_tax_elected(tax_unit, period):
    """Whether federal Schedule A line 5a holds general sales taxes.

    Without a reported election, line 5a holds sales tax only where it equals
    the sales tax and is closer to it than to the income tax, whether the
    formula (the larger of the two) or an input supplied it. The stored
    amounts must be within half a cent. A tie or an unmatched amount is income tax.
    """
    line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
    income_tax = add(
        tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
    )
    sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
    distance_from_income_tax = np.abs(line_5a - income_tax)
    distance_from_sales_tax = np.abs(line_5a - sales_tax)
    return sales_tax_elected(
        tax_unit,
        period,
        (distance_from_sales_tax <= 0.005)
        & (distance_from_sales_tax < distance_from_income_tax),
    )


def line_5a_state_income_tax(tax_unit, period):
    """State income tax deducted on federal Schedule A line 5a.

    The election or the matching rule above says whether line 5a holds income
    taxes. The amount is line 5a less local income taxes, so a supplied line
    5a, rather than the withholding estimate, sets it.
    """
    line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
    local_income_tax = add(tax_unit, period, ["local_income_tax"])
    return where(
        line_5a_sales_tax_elected(tax_unit, period),
        0,
        max_(line_5a - local_income_tax, 0),
    )
