from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.hhs_smi import smi_size_factor
from policyengine_us.variables.gov.states.ar.ade.oec.sra.ar_sra import (
    sra_attending_days,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)

# FSU §4.3.6 includes Schedule C practices, farms and K-1 businesses.
OTHER_BUSINESSES = (
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_s_corp_income",
)


def _raises_child(person, period):
    """Include parents and spouses, using filers as proxies for custodians."""
    year = period.this_year
    minor = person("is_child", year)
    # FSU §4.1 asks for the parents of the children who need the care.
    # Care through 18 follows FSU §5.6.1 for disability and the 2025–2027
    # CCDF state plan §2.2.1(c) for court supervision.
    child = person("is_ar_sra_age_eligible", period)
    first, second = co_resident_parent_indices(person, year)
    unlinked_child = child & (first < 0) & (second < 0)
    custodian = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        unlinked_child
    )
    # Parent IDs explain some of a person's own children, such as a grown daughter.
    own_children = person("own_children_in_household", year)
    parent = ~minor & (
        (linked_child_count(person, year, child) > 0)
        | (own_children > linked_child_count(person, year))
        | custodian
    )
    return ~minor & person.marital_unit.any(parent)


def _excluded_adult(person, period, parameters):
    # FSU §4.1: other adults "may be considered a separate eligibility group".
    # Keep the whole unit if a child has no identified adult in the unit.
    year = period.this_year
    p = parameters(period).gov.states.ar.ade.oec.sra
    adult = person("age", year) >= p.eligibility.adult_age_threshold
    if not p.in_effect:
        return np.zeros(person.count, dtype=bool)
    child = person("is_ar_sra_age_eligible", period)
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    linked = (first >= 0) & adult[first] & (unit[first] == unit)
    linked |= (second >= 0) & adult[second] & (unit[second] == unit)
    identified = person.spm_unit.any(child) & ~person.spm_unit.any(child & ~linked)
    # A missing count leaves a possible co-parent unless both parents are
    # known or the links identify this adult as the parent's own parent.
    raises = _raises_child(person, period)
    grandparent = linked_child_count(person, year, raises) > 0
    both_known = ~person.spm_unit.any(child & ((first < 0) | (second < 0)))
    count_known = reported(person, "own_children_in_household", year)
    # The state application lets other adults be a separate eligibility group.
    # The model keeps a full-time student in the group of the parents who
    # claim the student.
    child_of_raiser = (first >= 0) & raises[first] & (unit[first] == unit)
    child_of_raiser |= (second >= 0) & raises[second] & (unit[second] == unit)
    on_parents_return = person.tax_unit.any(raises) & (
        person("is_tax_unit_dependent", year)
        | ~person("is_tax_unit_head_or_spouse", year)
        | child_of_raiser
    )
    claimed = child_of_raiser & person("claimed_as_dependent_on_another_return", year)
    own_student = person("is_full_time_college_student", year) & (
        on_parents_return | claimed
    )
    return (
        adult
        & identified
        & ~raises
        & ~own_student
        & (grandparent | both_known | count_known)
    )


def sra_adult(person, period, parameters):
    p = parameters(period).gov.states.ar.ade.oec.sra.eligibility
    adult = person("age", period.this_year) >= p.adult_age_threshold
    return adult & ~_excluded_adult(person, period, parameters)


def sra_smi(spm_unit, period, parameters):
    """Both entered and calculated HHS medians describe the full SPM unit."""
    year = period.this_year
    monthly = spm_unit("hhs_smi", period)
    size = spm_unit("spm_unit_size", year)
    person = spm_unit.members
    # Pupils in care through 18 count even if excluded from adult tests:
    # FSU §5.6.1 for disability, 2025–2027 CCDF state plan §2.2.1(c)
    # for court supervision.
    in_care = person("is_ar_sra_child_eligible", period) & (
        sra_attending_days(person, period, parameters) > 0
    )
    out = _excluded_adult(person, period, parameters)
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    gone_1 = (first >= 0) & out[first] & (unit[first] == unit)
    gone_2 = (second >= 0) & out[second] & (unit[second] == unit)
    # A minor follows the separate group only if all linked parents leave.
    # Keep teen parents and children who may need care in this group.
    their_minor = (
        person("is_child", year)
        & ~person("is_ar_sra_age_eligible", period)
        & (linked_child_count(person, year) == 0)
        & (gone_1 | gone_2)
        & ((first < 0) | gone_1)
        & ((second < 0) | gone_2)
    )
    excluded = spm_unit.sum((out & ~in_care) | their_minor)
    factor = smi_size_factor(size - excluded, year, parameters)
    original = smi_size_factor(size, year, parameters)
    adjusted = (monthly * (factor / original)).astype(monthly.dtype)
    return where(excluded == 0, monthly, adjusted)


class ar_sra_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas SRA countable income"
    documentation = (
        "The model assesses other adults separately when it can identify them "
        "as neither parents nor their spouses. The inputs do not say whether "
        "Arkansas includes those adults in the family's eligibility group."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=19",
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=20",
        "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=22",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.ade.oec.sra
        # FSU §4.3.2 excludes children's SSI and Social Security; mask by adult status.
        person = spm_unit.members
        is_adult = sra_adult(person, period, parameters)
        per_person_components = [person(source, period) for source in p.income.sources]
        per_person_income = sum(per_person_components)
        if p.in_effect:
            raises_child = _raises_child(person, period)
            for source in OTHER_BUSINESSES:
                # A loss in one source cannot offset another source's income.
                profit = max_(person(source, period), 0)
                per_person_income = per_person_income + where(raises_child, profit, 0)
        return spm_unit.sum(per_person_income * is_adult)
