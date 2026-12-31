from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    HBWD_TABLE_START,
    MONTH_TO_YEAR_CENTS,
    yearly_countable_income,
)


class il_hbwd_premium(Variable):
    value_type = float
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities monthly premium"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://hfs.illinois.gov/medicalprograms/hbwd/premiums.html",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
    )
    defined_for = "il_hbwd_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.hfs.hbwd.premium

        earned, _ = yearly_countable_income(person, period, parameters, senior=False)
        unearned = person("il_hbwd_countable_unearned_income", period)

        # Use annual cents for the band starts, including the lower endpoint.
        thresholds = np.asarray(p.earned.thresholds) * MONTH_TO_YEAR_CENTS
        band = np.searchsorted(thresholds, earned, side="right")
        premium = np.asarray([0, *p.earned.amounts])[band] + p.unearned.calc(unearned)
        if period.start < HBWD_TABLE_START:
            return premium
        # Section 120.510(n)(3) specifies a separate amount for the
        # sixth earned band and third unearned band together.
        other_band = np.searchsorted(p.unearned.thresholds, unearned, side="right")
        return where((band == 6) & (other_band == 3), p.exceptional_amount, premium)
