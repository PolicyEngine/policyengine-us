from policyengine_us.model_api import *


class il_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets both of Illinois's wage tests: the 820 ILCS
    405/500(E) base-period tests with a possible wage record
    (il_ui_meets_base_period_test) and, for a claimant paid in an earlier
    benefit year, the § 607(B) test of pay earned since that year began
    (il_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Illinois Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=1",
    )

    def formula_2026(person, period, parameters):
        meets_base_period_test = person("il_ui_meets_base_period_test", period)
        meets_requalifying_test = person("il_ui_meets_requalifying_test", period)
        return meets_base_period_test & meets_requalifying_test
