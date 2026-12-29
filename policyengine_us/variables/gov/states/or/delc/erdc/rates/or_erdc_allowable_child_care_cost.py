from policyengine_us.model_api import *
from importlib import import_module

monthly_bill = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.hours.or_erdc_charged_hours"
).monthly_bill


class or_erdc_allowable_child_care_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC allowable child care cost"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0050",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        "https://www.oregon.gov/delc/providers/CCLD_Library/PTA-1070-Calculating-Payments-for-ERDC-EN.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible_child = person("or_erdc_eligible_child", period) & person(
            "or_erdc_filing_group_member", period
        )
        monthly_charge = monthly_bill(
            person, period, "or_erdc_monthly_billed_charge", -1
        )
        average_charge = person("pre_subsidy_childcare_expenses", period)
        charge = where(monthly_charge >= 0, monthly_charge, average_charge)
        # An hourly bill is paid at the provider's own hourly charge, up to the
        # published rate, for the payable hours only. So leave out the charge
        # for hours past the limit. Monthly rates pay for the month.
        charged_hours = person("or_erdc_charged_hours", period)
        payable_hours = person("or_erdc_payable_hours", period)
        full_time = person("or_erdc_full_time_rate_applies", period)
        payable_share = np.ones_like(charge)
        part_time = person("or_erdc_part_time_rate_applies", period)
        hourly = ~full_time & ~part_time & (charged_hours > 0)
        np.divide(payable_hours, charged_hours, out=payable_share, where=hourly)
        maximum_rate = person("or_erdc_maximum_monthly_rate", period)
        cost = min_(charge * payable_share, maximum_rate)
        return spm_unit.sum(where(eligible_child, cost, 0))
