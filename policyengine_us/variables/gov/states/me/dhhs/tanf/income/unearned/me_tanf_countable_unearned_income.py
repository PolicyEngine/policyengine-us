from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_child_support,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


class me_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        person = spm_unit.members
        income = person("me_tanf_unearned_income_person", period)
        unearned = spm_unit.sum(where(counts_income(person, period), income, 0))
        allocated = dependent_allocation(spm_unit, period, parameters)
        # Apply the monthly disregard once per unit. An adult's unused
        # allocation cannot offset the child's support.
        support_cents = np.rint(annual_child_support(spm_unit, period) * 100)
        excess = max_(support_cents - 1_200 * p.child_support_deduction, 0)
        return max_(unearned - allocated, 0) + excess / 1_200
