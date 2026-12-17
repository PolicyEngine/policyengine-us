from policyengine_us.model_api import *


class mi_ui_weekly_payable(Variable):
    """Weekly benefit after reductions for partial unemployment wages."""

    value_type = float
    entity = Person
    label = "Michigan unemployment insurance weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-48",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.partial
        wba = person("mi_ui_weekly_benefit_amount", period)
        earnings = max_(person("mi_ui_gross_weekly_earnings", period), 0)
        # Section 27(c)(2) reduces benefits by $0.50 per whole dollar.
        after_reduction = wba - p.earnings_reduction_rate * np.floor(earnings)
        # Section 27(c)(3) also caps the sum of benefits and actual earnings.
        combined_limit = p.combined_earnings_benefit_limit * wba - earnings
        return max_(0, min_(after_reduction, combined_limit))
