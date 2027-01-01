from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class va_tanf_in_second_unit(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "In the adult child's separate Virginia TANF assistance unit"
    # TANF Manual §§ 302.7 A and 302.8 A–B.
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=7",
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=16",
    )

    def formula(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        linked = (first >= 0) ^ (second >= 0)
        if not np.any(linked):
            return linked

        months = period.get_subperiods(MONTH)
        # Identify the potential units at year end. A younger parent can
        # still be a minor in earlier months (§ 302.8 A).
        child = person("va_tanf_is_dependent_child", months[-1])
        adult = ~child
        unit = person.spm_unit
        unit_id = unit.reference_entity.members_entity_id
        parent = np.maximum(first, second)
        # A chain of co-resident links to the older adult also establishes
        # that all members live together. Reject repeated and self links
        # before relying on the resolved indices, which omit those links.
        one = person("parent_1_id", period)
        two = person("parent_2_id", period)
        ids = person("person_id", period)
        invalid = ((one != 0) & (one == two)) | (
            (ids != 0) & ((one == ids) | (two == ids))
        )
        has_parent = linked & adult[parent] & (unit_id[parent] == unit_id)
        younger = adult & has_parent
        grandchild = child & has_parent & younger[parent]
        eligible = (
            (unit.sum(adult) == 2)
            & (unit.sum(younger) == 1)
            & ~unit.any(invalid | (child & ~has_parent))
            & ~unit.any(adult & ~younger & ((first >= 0) | (second >= 0)))
            & unit.any(grandchild)
            & unit.any(child & ~grandchild)
        )
        # Income allocation and deeming between units are unresolved.
        # Check sources separately so a loss cannot offset a receipt.
        for month in months:
            if not np.any(eligible):
                break
            limit = parameters(month).gov.states.va.dss.tanf.eligibility.age_limit
            minor = person("age_in_month", month) < limit.non_student
            minor_parent = younger & minor
            valid = person("va_tanf_is_dependent_child", month) == (
                child | minor_parent
            )
            valid &= person("va_tanf_unit_member", month)
            valid &= child | younger | ~minor
            sources = parameters(month).gov.hhs.tanf.cash.income.sources
            for source in (*sources.earned, *sources.unearned):
                valid &= add(person, month, [source]) == 0
            for name in (
                "tanf_gross_earned_income",
                "tanf_gross_unearned_income",
                "ssi",
            ):
                valid &= person(name, month) == 0
            eligible &= ~unit.any(~valid)
        return eligible & (younger | grandchild)


class va_tanf_second_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Size of the second Virginia TANF assistance unit"
    reference = va_tanf_in_second_unit.reference
    adds = ["va_tanf_in_second_unit"]


def monthly_second_unit_size(spm_unit, period, parameters):
    year = period.this_year
    size = spm_unit("va_tanf_second_unit_size", year)
    if not np.any(size):
        return size
    person = spm_unit.members
    parent = person("va_tanf_in_second_unit", year) & ~person(
        "va_tanf_is_dependent_child", year.get_subperiods(MONTH)[-1]
    )
    limit = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit.non_student
    age = person("age_in_month", period)
    birth = person("social_security_birth_month", year)
    # Annual age is age at year end. Prefer an actual monthly age.
    before_birthday = (
        (person("age", year) == limit)
        & (birth > period.start.month)
        & (birth <= 12)
        & ~person("medicaid_ltss_monthly_age_explicit_marker", period)
    )
    return where(spm_unit.any(parent & ((age < limit) | before_birthday)), 0, size)
