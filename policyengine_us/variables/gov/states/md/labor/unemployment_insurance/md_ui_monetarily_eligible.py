from policyengine_us.model_api import *


class md_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Maryland Unemployment Insurance"
    documentation = """
    Whether a claimant meets both of Maryland's wage tests: the base-period
    tests of Md. Code, Lab. & Empl. §§ 8-802 and 8-803, which give a weekly
    benefit amount above zero, and, for a claimant paid in an earlier benefit
    year, the § 8-910 test of wages earned since that year began
    (md_ui_meets_requalifying_test).
    """
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-910.pdf#page=1",
    )

    def formula(person, period, parameters):
        # The weekly benefit amount evaluates both base-period wage tests when
        # selecting a schedule line. Zero means that no line qualifies.
        meets_base_period_tests = person("md_ui_weekly_benefit_amount", period) > 0
        meets_requalifying_test = person("md_ui_meets_requalifying_test", period)
        return meets_base_period_tests & meets_requalifying_test
