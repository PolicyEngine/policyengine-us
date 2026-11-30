from policyengine_us.model_api import *


class ma_eaedc_reported_non_home_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC filing unit's reported non-home real-estate equity"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    default_value = -1
    # PDF pages 8-9, 11
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=8"
    documentation = (
        "Report accessible equity after liens in non-home real estate, including "
        "rentals, for the EAEDC filing unit. Include only the filing unit's share "
        "of jointly owned property. Report zero when the unit has no accessible "
        "equity. For the asset test, an omitted report or -1 leaves the filing "
        "unit's prior report in effect. When a household has any filing-unit "
        "reports, a unit that has never reported counts zero non-home equity. "
        "Households without filing-unit reports use the household equity inputs."
    )


def latest_reported_non_home_equity(spm_unit, period):
    variable = "ma_eaedc_reported_non_home_equity"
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
