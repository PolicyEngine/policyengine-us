from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class la_ui_weekly_benefit_amount(Variable):
    documentation = """
    One twenty-fifth of average quarterly wages in the base period, rounded
    down to a whole dollar and kept within the minimum and maximum, for a
    claimant who meets the base-period wage tests. It stays positive for one
    who fails only the R.S. 23:1601(9) test for a later benefit year, which
    multiplies it; la_ui is then zero.
    """

    value_type = float
    entity = Person
    label = "Louisiana UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83557",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83605",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance.wba
        # Whole cents, as the eligibility tests read these wages.
        bpw_cents = whole_cents(person("la_ui_base_period_wages", period))
        meets_test = person("la_ui_meets_base_period_test", period)
        # R.S. 23:1592(A): 1/25 of average wages across four quarters,
        # with a fractional dollar rounded down.
        statutory_amount = np.floor(bpw_cents / (p.quarters * p.divisor * 100))
        return meets_test * min_(max_(statutory_amount, p.min_amount), p.max_amount)
