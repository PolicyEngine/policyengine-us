from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start


class hi_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Hawaii UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        "https://labor.hawaii.gov/ui/tax-rate-schedule-and-weekly-benefit-amount/",
    )

    def formula(person, period, parameters):
        def amount(tree):
            return weekly_amount(
                person, period, tree.gov.states.hi.dlir.unemployment_insurance.wba
            )

        # HRS § 383-22(b): the maximum is the one of the year the benefit year began.
        return read_at_claim_start(person, period, parameters, "2020-01-01", amount)


def weekly_amount(person, period, p):
    # HRS § 383-22(b): one twenty-first of high-quarter wages, computed to
    # the next higher multiple of $1, at least $5 and at most the annual
    # maximum weekly benefit amount.
    high_quarter_wages = claim_wages(person)("hi_ui_high_quarter_wages", period)
    rounded_amount = np.ceil(high_quarter_wages / p.divisor)
    return min_(max_(rounded_amount, p.min_amount), p.max_amount)
