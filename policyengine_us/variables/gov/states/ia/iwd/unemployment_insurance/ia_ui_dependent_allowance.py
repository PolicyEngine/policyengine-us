from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
)


class ia_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI weekly benefit increase attributable to dependents"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    documentation = (
        "Reporting output for comparing states' dependent increases, not an "
        "Iowa statutory amount: the weekly benefit amount minus the "
        "zero-dependent weekly benefit amount. Iowa pays no separate "
        "dependents' allowance; dependents change the high-quarter wage "
        "fraction and the maximum weekly benefit amount. No other variable "
        "reads this one."
    )
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)

    def formula(person, period, parameters):
        high = person("ia_ui_high_quarter_wages", period)
        wba = person("ia_ui_weekly_benefit_amount", period)

        def allowance(tree):
            p = tree.gov.states.ia.iwd.unemployment_insurance.wba
            zero_dependent_wba = clip(
                np.floor(high / p.divisor.zero), p.minimum.zero, p.maximum.zero
            )
            return max_(wba - zero_dependent_wba, 0)

        return read_at_benefit_year_start(person, period, parameters, allowance)
