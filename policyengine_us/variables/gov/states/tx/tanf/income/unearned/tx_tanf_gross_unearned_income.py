from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
    monthly_income,
)


class tx_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF gross unearned income"
    documentation = (
        "Unearned income before deductions. Only child support for a person who "
        "receives SSI, for a parent disqualified by immigration status, whose other "
        "income is in tx_tanf_applied_income, and for an adult with such a status "
        "whom parent ids rule out as a parent. In a home with "
        "tx_tanf_has_unsettled_income, everyone's unearned income."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.law.cornell.edu/regulations/texas/1-TAC-372-601",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
        # A-1326.2, for the child support.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1320-types-income",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.tx.tanf.income.sources.unearned
        other_sources = [s for s in sources if s != "child_support_received"]
        # tx_tanf_applied_income counts a disqualified parent's income, and § 372.403
        # does not list other adults outside the certified group.
        applied = person("tx_tanf_immigration_disqualified_parent", period)
        not_counted = person("tx_tanf_immigration_disqualified_non_parent", period)
        other_income = where(
            person.spm_unit("tx_tanf_has_unsettled_income", period),
            monthly_income(person, period, other_sources),
            where(
                applied | not_counted, 0, counted_income(person, period, other_sources)
            ),
        )
        if "child_support_received" not in sources:
            return other_income
        return other_income + person("tx_tanf_gross_child_support", period)
