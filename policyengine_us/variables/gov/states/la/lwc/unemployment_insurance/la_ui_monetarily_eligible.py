from policyengine_us.model_api import *


class la_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets both of Louisiana's wage tests: the base-period
    tests (la_ui_meets_base_period_test) and, for a claimant paid in an earlier
    benefit year, the R.S. 23:1601(9) test of insured wages earned since that
    year began (la_ui_meets_requalifying_test). The statute makes the second a
    disqualification that later work can end. It bars every payment, so the
    model applies it here.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Louisiana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615",
    )

    def formula(person, period, parameters):
        meets_base_period_test = person("la_ui_meets_base_period_test", period)
        meets_requalifying_test = person("la_ui_meets_requalifying_test", period)
        return meets_base_period_test & meets_requalifying_test
