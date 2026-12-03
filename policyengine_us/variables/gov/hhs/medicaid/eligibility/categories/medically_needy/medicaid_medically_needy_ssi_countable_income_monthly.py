from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


class medicaid_medically_needy_ssi_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI countable income under the state's Medicaid income rules"
    unit = USD
    definition_period = MONTH
    documentation = "SSI countable income for Medicaid's medically needy test. It equals ssi_countable_income_monthly, except that a state whose rules count the interest and dividends SSI excludes counts the person's own, and an eligible spouse's, here. A supplied ssi_countable_income is used as given."
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.601",
        "https://www.law.cornell.edu/cfr/text/42/435.121",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
    )

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "ssi_countable_income")
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        unearned_income = _ssi_couple_income(
            person, period, "medicaid_senior_or_disabled_unearned_income"
        )
        return ssi_countable_income(
            person, period, parameters, unearned_income=unearned_income
        )
