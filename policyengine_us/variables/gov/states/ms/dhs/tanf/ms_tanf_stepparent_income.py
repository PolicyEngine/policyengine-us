from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._need_standard import (
    need_standard,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_case_is_unsettled import (
    split_couple,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        first, second = co_resident_parent_indices(person, year)
        unit = person.tax_unit.reference_entity.members_entity_id
        own = dependent & (
            ((first >= 0) & step[first] & (unit[first] == unit))
            | ((second >= 0) & step[second] & (unit[second] == unit))
        )
        first_id = person("parent_1_id", year)
        second_id = person("parent_2_id", year)
        both_known = (first_id != 0) & (second_id != 0) & (first_id != second_id)
        uncertain = person.tax_unit.any(dependent & ~own & ~both_known)

        # Page 476 pools the children's income up to their combined share.
        # Round money inputs to cents, leaving the share unrounded.
        income = max_(earned + unearned, 0)
        contribution = np.round(income.astype(np.float64), 2)
        share = need.astype(np.float64) * person.tax_unit.sum(own) / size
        children = person.tax_unit.sum(where(own, contribution, 0))
        others = person.tax_unit.sum(where(dependent & ~own, contribution, 0))
        # An unresolved dependent keeps the earlier trial budget for this unit.
        previous = person.tax_unit.sum(
            where(dependent, min_(income, p.need_standard.additional_person), 0)
        )
        paid_out = person("child_support_expense", period, options=[DIVIDE]) + person(
            "alimony_expense", period, options=[DIVIDE]
        )
        wages = max_(earned - p.income.deductions.work_expense, 0)
        net = wages + unearned - paid_out
        surplus = where(
            uncertain | (size == 1),
            net + previous - need,
            np.round(net.astype(np.float64), 2) + min_(children, share) + others - need,
        )
        return where(step, max_(surplus, 0), 0)
