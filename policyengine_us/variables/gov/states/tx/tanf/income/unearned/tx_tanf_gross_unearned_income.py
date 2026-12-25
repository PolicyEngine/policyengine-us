from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
)


class tx_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF gross unearned income"
    documentation = (
        "Unearned income before deductions. Zero for a person who receives SSI. For "
        "a parent disqualified by immigration status, only child support received; "
        "the rest is in tx_tanf_applied_income."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.law.cornell.edu/regulations/texas/1-TAC-372-601",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
        # A-1326.2.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1320-types-income",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.tx.tanf.income.sources.unearned
        # tx_tanf_applied_income counts a disqualified parent's income, except
        # ongoing child support, which A-1326.2 treats as the children's income.
        applied = person("tx_tanf_immigration_disqualified_parent", period)
        child_support = [s for s in sources if s == "child_support_received"]
        return where(
            applied,
            counted_income(person, period, child_support),
            counted_income(person, period, sources),
        )
