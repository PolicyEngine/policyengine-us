from policyengine_us.model_api import *


class sd_tanf_reported_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF assistance unit's reported real estate equity"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.SD
    default_value = -1
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A04.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A04%3A08.html",
    )
    documentation = (
        "Enter the unit's own share of real estate other than the home, after "
        "debts. Leave out a housemate's property, land that the United States "
        "holds in trust for a member, property that the unit can't sell or use, "
        "and the property of a relative who raises the child and isn't the "
        "parent. Enter 0 for the months, six at most, in which the state waives "
        "the resource limit because the property is on the market; the state "
        "takes the aid of those months back if the property isn't sold in time. "
        "An amount holds until the unit's next entry, so the first month after "
        "a waiver needs an entry too. An omitted entry or -1 keeps the unit's "
        "latest earlier entry. Without any entry, the unit has an equal share of "
        "household_other_real_estate_equity."
    )


def latest_reported_real_estate_equity(spm_unit, period):
    """Each unit's entry for the month or its latest earlier one, else -1."""
    variable = "sd_tanf_reported_real_estate_equity"
    equity = spm_unit(variable, period)
    if (equity >= 0).all():
        return equity

    simulation = spm_unit.simulation
    holder = simulation.get_holder(variable)
    earlier_reports = (
        report_period
        for report_period in holder.get_input_periods(simulation.branch_name)
        if report_period.start < period.start
    )
    for report_period in sorted(earlier_reports, reverse=True):
        equity = where(equity >= 0, equity, spm_unit(variable, report_period))
        if (equity >= 0).all():
            break
    return equity
