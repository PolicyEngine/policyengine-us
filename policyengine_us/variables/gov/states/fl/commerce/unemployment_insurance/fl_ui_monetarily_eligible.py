from policyengine_us.model_api import *


class fl_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets both of Florida's wage tests: the base-period
    tests (fl_ui_meets_base_period_test) and, for a claimant paid in an earlier
    benefit year, the test in Fla. Stat. § 443.091(2) of pay earned since that
    year began (fl_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Florida Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2026/443.111",
        "https://www.flsenate.gov/Laws/Statutes/2026/443.091",
    )

    def formula_2026_01_01(person, period, parameters):
        meets_base_period_test = person("fl_ui_meets_base_period_test", period)
        meets_requalifying_test = person("fl_ui_meets_requalifying_test", period)
        return meets_base_period_test & meets_requalifying_test
