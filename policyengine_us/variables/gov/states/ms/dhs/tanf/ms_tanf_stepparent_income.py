from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._need_standard import (
    need_standard,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_case_is_unsettled import (
    split_couple,
)


class ms_tanf_stepparent_income(Variable):
    value_type = float
    entity = Person
    label = "Stepparent income deemed to the Mississippi TANF assistance unit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    # PDF pages 263, 474-476, 969
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=263"

    def formula_2015(person, period, parameters):
        year = period.this_year
        _, excluded = split_couple(person, period, parameters)
        in_case = person("ms_tanf_is_assistance_unit_member", period)
        step = (
            excluded & ~in_case & ~person.spm_unit("ms_tanf_case_is_unsettled", period)
        )
        if not np.any(step):
            return np.zeros(person.count)

        p = parameters(period).gov.states.ms.dhs.tanf
        spouse = person("ssi_co_resident_spouse_index", year)
        dependent = (
            person("is_tax_unit_dependent", year)
            & ~person("ms_tanf_meets_child_age_limit", period)
            & ~in_case
            & ~person("ms_tanf_receives_ssi", period)
            & ~step
            & ~((spouse >= 0) & step[spouse])
        )
        size = 1 + person.tax_unit.sum(dependent).astype(int)
        need = need_standard(size, p.need_standard)
        earned = person("tanf_gross_earned_income", period)
        # Support already attributed to assistance children stays in their budget.
        unearned = person("tanf_gross_unearned_income", period) - person(
            "ms_tanf_gross_unearned_income", period
        )
        # Each dependent can cover only their own share of the need.
        contribution = min_(
            max_(earned + unearned, 0), p.need_standard.additional_person
        )
        dependent_income = person.tax_unit.sum(where(dependent, contribution, 0))
        paid_out = person("child_support_expense", period, options=[DIVIDE]) + person(
            "alimony_expense", period, options=[DIVIDE]
        )
        wages = max_(earned - p.income.deductions.work_expense, 0)
        surplus = wages + unearned - paid_out + dependent_income - need
        return where(step, max_(surplus, 0), 0)
