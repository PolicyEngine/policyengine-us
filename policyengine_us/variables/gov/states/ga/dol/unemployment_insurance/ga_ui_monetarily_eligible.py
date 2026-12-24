from policyengine_us.model_api import *


class ga_ui_monetarily_eligible(Variable):
    documentation = """
    Whether insured base-period wages establish a weekly benefit (O.C.G.A.
    § 34-8-193(a)-(c)) and, for a claimant with an earlier benefit year,
    whether insured wages earned between the filing of the two claims meet the
    § 34-8-193(g) test (ga_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Georgia UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.GA
    # PDF pages 67-68, 71
    reference = (
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67",
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=71",
    )

    def formula_2026(person, period, parameters):
        has_weekly_benefit = person("ga_ui_weekly_benefit_amount", period) > 0
        return has_weekly_benefit & person("ga_ui_meets_requalifying_test", period)
