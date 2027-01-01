from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_benefit_amount import (
    wages_left,
    weekly_benefit_amount,
)


class ks_ui_weekly_benefit_amount(Variable):
    documentation = """
    What the claim pays for a full week: 4.25% of the wages in the highest
    quarter, held to the minimum and maximum, with any fraction of a dollar
    dropped (K.S.A. 44-704(b)). The minimum and maximum are those in force on
    the day in unemployment_insurance_benefit_year_start_day (44-704(c), (d)
    and (e)). ks_ui says what to enter.

    Most claims use ks_ui_high_quarter_wages. A claimant who falls short of
    ks_ui_meets_requalifying_test can lose wages (44-705(e)), so that claim
    uses ks_ui_high_quarter_wages_after_removal. The result is never below the
    minimum, so a claimant with no wages left still shows an amount here,
    though ks_ui pays nothing.
    """

    value_type = float
    entity = Person
    label = "Kansas UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )

    def formula(person, period, parameters):
        _, high_quarter_left, _ = wages_left(person, period, parameters)
        high_quarter_wages = where(
            person("ks_ui_meets_requalifying_test", period),
            claim_wages(person)("ks_ui_high_quarter_wages", period),
            high_quarter_left,
        )
        return weekly_benefit_amount(high_quarter_wages, person, period, parameters)
