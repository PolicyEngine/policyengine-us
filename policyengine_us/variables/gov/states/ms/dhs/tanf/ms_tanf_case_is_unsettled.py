from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    is_under_age_limit,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._need_standard import (
    need_standard,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_is_family_member import (
    MINIMUM_YEARS_OLDER_THAN_CHILD,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_any,
    linked_child_count,
)


class ms_tanf_case_is_unsettled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF case that the entries leave open"
    documentation = (
        "True where two families with the same entries have different grants by "
        "law and leaving somebody out could make a right grant wrong. Every "
        "relative with an eligible status then counts, with all income, also on "
        "SSI. There are four such cases. (1) Child support is entered on an adult, "
        "one child is on SSI, somebody else under 21 is in the case, and the "
        "support would end the grant if all of it counted. Enter the support on "
        "each person it is for. (2) Child support is entered on an adult who is "
        "left out for immigration status, and one child is left out for it, too, "
        "but another isn't. Enter the support on each child. (3) An adult is on "
        "SSI, an adult marked as not related could be the other parent, and a "
        "child has no parent ids. Enter the ids. (4) All children are on SSI, "
        "without parent ids, an adult on SSI could be their parent or their "
        "grandparent's own child, and child support would end the grant if all "
        "of it counted. Enter the ids."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=152",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.ms.dhs.tanf
        age = person("age", year)
        related = person("is_related_to_head_or_spouse", year)
        citizen = person("is_citizen_or_legal_immigrant", year)
        family_member = person("ms_tanf_is_family_member", period)
        on_ssi = person("ms_tanf_receives_ssi", period)
        child = person("ms_tanf_meets_child_age_limit", period)
        under_21 = is_under_age_limit(person, period, p.child_support_age_limit)
        member = family_member & citizen & ~on_ssi
        child_in_case = spm_unit.any(member & child)

        support = person("child_support_received", period)
        need = need_standard(spm_unit.sum(member).astype(int), p.need_standard)
        unmet_need = spm_unit.project(need) - support
        ends_grant = (support > 0) & (
            unmet_need * p.unmet_need_rate < p.minimum_payment
        )

        # 1. The support can be for a child on SSI or for somebody in the case.
        first, second = co_resident_parent_indices(person, year)
        names_no_parent = (first < 0) & (second < 0)
        ssi_child = family_member & child & on_ssi
        has_ssi_child = (
            is_parent_of_any(person, year, ssi_child)
            | person.spm_unit.any(ssi_child & names_no_parent)
            | (linked_child_count(person, year, on_ssi & ~child & under_21) > 0)
        )
        paid_in_case = member & ~child & has_ssi_child
        paid_outside_case = (
            related
            & citizen
            & ~family_member
            & ~under_21
            & names_no_parent
            & person.spm_unit.any(ssi_child)
        )
        support_is_open = spm_unit.any(
            (paid_in_case | paid_outside_case) & ends_grant
        ) & spm_unit.any(member & under_21)

        # 2. The support can be for a child who is left out for immigration
        # status, whose income counts in part, or for a child in the case.
        left_out = family_member & ~citizen & ~on_ssi
        immigrant_support_is_open = (
            spm_unit.any(left_out & ~child & (support > 0))
            & spm_unit.any(left_out & child)
            & child_in_case
        )

        # 3. The unrelated adult can be the other parent or a roommate.
        child_without_ids = family_member & child & ~has_parent_ids(person, year)
        youngest = person.spm_unit.min(where(child_without_ids, age, np.inf))
        could_be_parent = ~child & (age - youngest >= MINIMUM_YEARS_OLDER_THAN_CHILD)
        ssi_adult = family_member & ~child & on_ssi
        parent_is_open = spm_unit.any(ssi_adult) & spm_unit.any(
            could_be_parent & ~related & ~family_member
        )

        # 4. The adult on SSI can be the children's parent. Then nobody is in the
        # case, because the grandparent isn't a caretaker next to a parent.
        oldest_member = person.spm_unit.max(where(member, age, -np.inf))
        grandparent_is_open = (
            spm_unit.any(ends_grant)
            & ~child_in_case
            & spm_unit.any(
                ssi_adult
                & could_be_parent
                & (linked_child_count(person, year) == 0)
                & (oldest_member - age >= MINIMUM_YEARS_OLDER_THAN_CHILD)
            )
        )
        return (
            support_is_open
            | immigrant_support_is_open
            | parent_is_open
            | grandparent_is_open
        )
