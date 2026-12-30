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
        "https://www.dhs.state.il.us/page.aspx?item=37299",
        "https://hfs.illinois.gov/medicalprograms/hbwd/premiums.html",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
    )
    defined_for = "il_hbwd_eligible"

    def formula(person, period, parameters):
        if period.start < HBWD_TABLE_START:
            return person.filled_array(0)
        p = parameters(period).gov.states.il.hfs.hbwd.premium
        earned, _ = yearly_countable_income(person, period, parameters, senior=False)
        # IDHS PM 06-24-07 counts each worker's SSI payment for that
        # month's premium only. It stays outside the eligibility budget.
        unearned = person("il_hbwd_countable_unearned_income", period) + max_(
            person("ssi", period), 0
        )

        # Each axis includes the lower endpoint. Retain annual cents for
        # earnings so a fractional monthly share stays below the next band.
        starts = np.asarray(p.band_starts)
        row = np.searchsorted(starts * MONTH_TO_YEAR_CENTS, earned, side="right")
        column = np.searchsorted(starts, unearned, side="right")
        return np.asarray(p.matrix)[row, column]
