from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


class ssi_marital_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Combined SSI unearned income of the two spouses"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1802#p-416.1802(b)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.414#p-416.414(a)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.414#p-416.414(b)(3)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(11)",
    )

    def formula(person, period, parameters):
        # 416.1802(b)(1): with an eligible spouse 'we will count your combined
        # income'. Combine the two spouses, not every member of the unit.
        # 416.414(b)(3) counts 'each individual's own countable income' in a
        # month one spouse spends throughout in a medical treatment facility,
        # from the start of the month to its end (416.414(a)(1)), so each
        # month follows its own status.
        # 416.1124(c)(11) leaves out one-third of a child's support payments.
        # A child is unmarried, so this never comes off a couple's income.
        return _ssi_couple_income(person, period, "ssi_unearned_income") - person(
            "ssi_child_support_exclusion", period
        )
