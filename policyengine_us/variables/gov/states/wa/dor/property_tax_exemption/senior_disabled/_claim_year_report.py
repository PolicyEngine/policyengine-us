"""Read a figure that must be reported again for each claim year."""

from policyengine_us.model_api import *


def claim_year_report(tax_unit, name, period):
    """The figure reported for this collection year, or else the variable's
    default, which marks a missing report.

    Core carries an input into later years. The reported income describes one
    assessment year and the valuation one collection year, so a carried figure
    is not a report. A reported zero is, and so is a figure entered for a span
    of years that includes this one, unless an entry that starts later replaced
    it. A formula, which only a reform can give these inputs, calculates the
    period's own figure and so counts too.
    """
    # Read the variable before testing for an input. The test calculates
    # nothing, so without this read a branch that enters the report would keep
    # a result its parent had already calculated.
    value = tax_unit(name, period)
    simulation = tax_unit.simulation
    holder = simulation.get_holder(name)
    variable = simulation.tax_benefit_system.get_variable(name)
    if variable.get_formula(period) is not None or variable.adds or variable.subtracts:
        return value
    # Core reads the latest input that starts by this period.
    latest_input = max(
        (
            entered
            for entered in holder.get_input_periods(simulation.branch_name)
            if entered.start <= period.start
        ),
        key=lambda entered: (entered.start, entered.stop),
        default=None,
    )
    if latest_input is not None and latest_input.stop >= period.stop:
        return value
    return holder.default_array()


def reported_income(tax_unit, period):
    """The assessment year's combined disposable income and whether it was entered."""
    income = claim_year_report(
        tax_unit, "wa_pte_reported_combined_disposable_income", period
    )
    # Only negative zero marks an omitted report. A loss or ordinary zero counts.
    return income, np.isfinite(income) & ((income != 0) | ~np.signbit(income))


def bill_income(tax_unit, period):
    """RCW 84.36.383(2) counts the assessment year's income, so a report for it
    replaces the estimate from the collection year."""
    income, entered = reported_income(tax_unit, period)
    estimate = tax_unit("wa_pte_combined_disposable_income", period)
    return where(entered, income, estimate)
