from policyengine_us.model_api import *


class ga_ui_weekly_payable(Variable):
    """Weekly payment after the deduction for earnings above the disregard."""

    value_type = float
    entity = Person
    label = "Georgia UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ga_ui_monetarily_eligible"
    reference = (
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=70",
        "https://rules.sos.ga.gov/gac/300-2-1",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ga.dol.unemployment_insurance.partial
        weekly_amount = person("ga_ui_weekly_benefit_amount", period)
        gross_earnings = person("ga_ui_gross_weekly_earnings", period)
        excess_earnings = max_(gross_earnings - p.disregard, 0)
        deductible_earnings = np.floor(excess_earnings + 0.5)
        return max_(weekly_amount - deductible_earnings, 0)
