from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class la_fitap_ssi_income_rule_applies(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP SSI income rule applies"
    definition_period = YEAR
    defined_for = StateCode.LA
    documentation = (
        "Keep the previous calculation all year if countable gross earnings "
        "exceed the standard deduction in any month. The remaining months of "
        "the lifetime deduction are unknown. Earnings of somebody outside the "
        "filing unit do not matter here. Child support received by an "
        "adult on SSI is ambiguous when children have different SSI statuses "
        "or the adult may be a grown child. Parent IDs or a tax role other "
        "than head or spouse identify a possible grown child unless an own "
        "child count or a child's parent ID shows they have children."
        " Support known to belong solely to an excluded recipient is unambiguous."
    )
    reference = (
        "https://www.doa.la.gov/media/gvbfvsfx/9912.pdf#page=80",
        "https://public.powerdms.com/LADCFS/documents/399052#page=4",
    )

    def formula_2011_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        has_parent = (person("co_resident_parent_1_index", period) >= 0) | (
            person("co_resident_parent_2_index", period) >= 0
        )
        head_or_spouse = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        has_children = (person("own_children_in_household", period) > 0) | (
            linked_child_count(person, period) > 0
        )
        possible_grown_child = (has_parent | ~head_or_spouse) & ~has_children
        for_excluded_recipient = person(
            "la_fitap_support_for_excluded_recipient", period
        )
        age = person("age", period)
        applies = spm_unit.filled_array(True, dtype=bool)
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov
            income = p.states.la.dcfs.fitap.income
            excluded = person("la_fitap_ssi_recipient_excluded", month)
            earnings = person("tanf_gross_earned_income", month)
            counts = ~excluded | np.logical_not(income.exclude_ssi_recipient_income)
            counts &= ~person("la_fitap_outside_filing_unit", month)
            above_standard = spm_unit.any(
                counts & (earnings > income.deductions.standard)
            )

            limit = p.hhs.tanf.cash.eligibility.age_limit
            student = person("is_in_secondary_school", month)
            child = age < where(student, limit.student, limit.non_student)
            support = add(person, month, ["child_support_received"])
            adult_support = excluded & ~child & (support > 0) & ~for_excluded_recipient
            ambiguous = spm_unit.any(child & ~excluded) & (
                (spm_unit.any(child & excluded) & spm_unit.any(adult_support))
                | spm_unit.any(adult_support & possible_grown_child)
            )
            applies = applies & ~above_standard & ~ambiguous
        return applies
