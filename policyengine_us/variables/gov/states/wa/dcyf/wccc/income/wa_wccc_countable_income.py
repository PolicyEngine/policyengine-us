from policyengine_us.model_api import *


class wa_wccc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0060",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0065",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        outside = person("wa_wccc_is_outside_family", period) | person(
            "wa_wccc_custodian_not_counted", period
        )
        # Preserve the order of aggregation for households with multiple earners.
        income = 0
        for source in parameters(period).gov.states.wa.dcyf.wccc.sources:
            income = income + spm_unit.sum(where(outside, 0, person(source, period)))
        paid = person("child_support_expense", period)
        return income - spm_unit.sum(where(outside, 0, paid))
