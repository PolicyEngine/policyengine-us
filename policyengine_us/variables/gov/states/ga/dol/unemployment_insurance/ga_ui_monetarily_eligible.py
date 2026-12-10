from policyengine_us.model_api import *


class ga_ui_monetarily_eligible(Variable):
    """Whether insured base-period wages establish a weekly benefit."""

    value_type = bool
    entity = Person
    label = "Georgia UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.GA
    # PDF pages 67-68
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67"

    def formula_2026(person, period, parameters):
        return person("ga_ui_weekly_benefit_amount", period) > 0
