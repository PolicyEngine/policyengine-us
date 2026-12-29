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
        # OAR 414-175-0050(2)(a) allows the lesser of the charge and the rate
        # limit. A flat monthly fee can cover more hours than the authorized ones,
        # so the whole fee counts. Of an hourly bill, 414-175-0075(8) pays only the
        # payable hours.
        billed_hours = person("or_erdc_charged_hours", period)
        payable_hours = person("or_erdc_payable_hours", period)
        payable_share = np.ones(person.count)
        np.divide(
            payable_hours, billed_hours, out=payable_share, where=billed_hours > 0
        )
        by_hour = person("or_erdc_provider_bills_by_hour", period)
        charge = where(by_hour, charge * min_(payable_share, 1), charge)
        maximum_rate = person("or_erdc_maximum_monthly_rate", period)
        cost = min_(charge, maximum_rate)
        return spm_unit.sum(where(eligible_child, cost, 0))
