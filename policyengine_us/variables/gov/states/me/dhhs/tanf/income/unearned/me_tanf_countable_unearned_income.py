from policyengine_us.model_api import *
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
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-331",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 22 M.R.S. Section 3762: First $50/month of child support
        # is excluded from income calculations
        p = parameters(period).gov.states.me.dhhs.tanf

        person = spm_unit.members
        support = person("child_support_received", period.this_year) / 12
        gross = person("me_tanf_gross_unearned_income", period)
        # Rule 120A IV E(4): preserve support whoever reports it.
        gross_unearned = spm_unit.sum(
            where(counts_income(person, period), gross, support)
        )
        child_support = spm_unit.sum(support)
        child_support_deduction = min_(child_support, p.child_support_deduction)

        allocated = dependent_allocation(spm_unit, period, parameters)
        return max_(gross_unearned - allocated - child_support_deduction, 0)
