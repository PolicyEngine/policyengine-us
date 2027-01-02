from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.assistance_unit._allocation import (
    ga_tanf_allocation,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.assistance_unit.ga_tanf_is_deprivation_excluded import (
    _beside_named_parents,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    both_parents_home,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    round_net_income,
    truncate_monthly_amount,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income.ga_tanf_gross_earned_income import (
    parents_farm_profit,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import is_enrolled


class ga_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to income"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        # PDF pages 29-30,56
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=29",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        # Section 1645: an applicant's child support counts in both income
        # tests. For an enrolled family, child support up to the Gap is
        # excluded and the amount above the Gap counts in both tests.
        child_support = spm_unit("ga_tanf_countable_child_support", period)
        gross = member * add(
            person,
            period,
            ["ga_tanf_gross_earned_income", "ga_tanf_gross_unearned_income"],
        )
        # Section 1635 Step 3 uses gross income before any work or care deductions.
        allocation = ga_tanf_allocation(spm_unit, period, parameters, gross)
        deemed = spm_unit("ga_tanf_deemed_income", period)
        gross_income = truncate_monthly_amount(
            spm_unit.sum(gross) - allocation + deemed + child_support
        )
        gross_income_ceiling = spm_unit("ga_tanf_gross_income_ceiling", period)
        # Rule 290-2-28-.13(4) and the state plan require income below the ceiling.
        passes_gross_test = gross_income < gross_income_ceiling

        countable_income = spm_unit("ga_tanf_countable_income", period)
        net_income = round_net_income(countable_income + child_support)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        passes_net_test = net_income < standard_of_need

        # Section 1605, Step 7: an applicant's income before the work deduction,
        # less care costs, must be below the standard of need too. Include
        # families budgeting a named married stepparent separately.
        # Section 1635, Steps 6 to 10: where a member's income is allocated
        # to an ineligible spouse or child, the trial budget subtracts the
        # work deduction too and equals the final budget, so the net test covers it.
        if period.start.year >= 2020:
            farms = spm_unit.any(parents_farm_profit(person, period) > 0)
            two_parents = spm_unit.any(
                person("ga_tanf_is_deprived_child", period)
                & both_parents_home(person, period.this_year)
            )
            _, stepchild = _beside_named_parents(
                person, period, parameters, person("ga_tanf_is_child", period)
            )
            trial_applies = (farms & two_parents) | (
                spm_unit.any(stepchild) & ~(allocation > 0)
            )
            applicant = ~is_enrolled(spm_unit, period)
            care = spm_unit("ga_tanf_childcare_deduction", period)
            trial_income = truncate_monthly_amount(gross_income - care)
            fails_trial = applicant & (trial_income >= standard_of_need)
            passes_net_test = passes_net_test & ~(trial_applies & fails_trial)

        return passes_gross_test & passes_net_test
