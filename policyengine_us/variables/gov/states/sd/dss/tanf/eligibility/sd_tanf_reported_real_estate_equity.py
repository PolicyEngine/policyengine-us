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
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
    )
    documentation = (
        "Report the assistance unit's share of real estate other than its home, "
        "after debts. Exclude property belonging to housemates or a nonparent "
        "caretaker relative, property the unit cannot sell or use, and land "
        "held in trust by the United States for a unit member. Report zero "
        "during an approved sale waiver of up to six months. The state recovers "
        "aid for those months if the property is not sold in time. An omitted "
        "or negative entry keeps this unit's last report in effect, so enter "
        "the equity again in the first month after the waiver."
    )


def latest_reported_real_estate_equity(spm_unit, period):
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
