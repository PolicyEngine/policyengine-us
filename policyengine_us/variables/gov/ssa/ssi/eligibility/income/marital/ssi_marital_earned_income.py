from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    ssi_separate_budgets,
)


class ssi_marital_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Combined SSI earned income of the two spouses"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1802#p-416.1802(b)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.414#p-416.414(a)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.414#p-416.414(b)(3)",
    )

    def formula(person, period, parameters):
        # 416.1802(b)(1): with an eligible spouse 'we will count your combined
        # income'. Combine the two spouses, not every member of the unit.
        # 416.414(b)(3) counts 'each individual's own countable income' in a
        # month one spouse spends throughout in a medical treatment facility,
        # from the start of the month to its end (416.414(a)(1)), so each
        # month follows its own status.
        pooled_earnings = _ssi_couple_income(
            person, period, "ssi_earned_income_after_spousal_loss"
        )
        # In a month with separate budgets, a spouse's loss stays out as well.
        # At home, pool earnings for two eligible spouses. From 1975 a
        # spouse failing citizenship is ineligible and the individual
        # claimant uses deeming (416.1801(c), 416.1163). Each is treated
        # individually when homeless (SI 01310.140 B.1.b), apart
        # (416.1160), or when one has the covered facility rate above.
        return where(
            ssi_separate_budgets(person, period),
            max_(person("ssi_earned_income", period), 0),
            pooled_earnings,
        )
