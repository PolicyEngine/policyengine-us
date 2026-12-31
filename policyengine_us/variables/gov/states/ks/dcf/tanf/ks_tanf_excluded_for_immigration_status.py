import numpy as np

from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def tanf_children(person, period, parameters):
    # Apply the same child definition before the federal series starts.
    age_date = max(str(period.start), "2010-07-01")
    p = parameters(age_date).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period)
    return person("age", period) < where(student, p.student, p.non_student)


def claims_unlinked_child(person, period, unlinked_child):
    units = person.spm_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    claims = np.zeros(person.count, dtype=bool)
    for other in group_member_indices(person.tax_unit):
        same_unit = (other >= 0) & (other != rows) & (units[other] == units)
        claims |= same_unit & unlinked_child[other]
    return claims & person("is_tax_unit_head_or_spouse", period)


def entered_nonparent(person, period):
    if not has_input_for_period(person.simulation, "is_parent", period):
        return np.zeros(person.count, dtype=bool)
    entered = entered_by_person(person, "is_parent", period)
    return entered & ~person("is_parent", period)


def lone_parent_by_count(person, period, child):
    """The only adult beside a child whose one parent id names nobody at home.

    An uncle or aunt has the same entries, except for a count of own
    children that no id explains. Two parent ids that both name somebody
    elsewhere leave no room for a parent at home.
    """
    alone = ~child & (person.spm_unit.sum(~child) == 1)
    counts_child = person("own_children_in_household", period) > linked_child_count(
        person, period
    )
    first, second = co_resident_parent_indices(person, period)
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    one_parent_elsewhere = (
        child
        & has_parent_ids(person, period)
        & ~both_named
        & (first < 0)
        & (second < 0)
    )
    return (
        alone
        & counts_child
        & person.spm_unit.any(one_parent_elsewhere)
        & ~entered_nonparent(person, period)
    )


class ks_tanf_excluded_for_immigration_status(Variable):
    value_type = bool
    entity = Person
    label = "Mandatory member excluded from Kansas TANF for immigration status"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4110.htm#4111",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm#4113",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6510",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6500.htm#6520",
    )

    # Federal law has defined qualified noncitizens since August 22, 1996
    # (8 U.S.C. 1641), so 1997 is the first full year with an exclusion.
    def formula_1997(person, period, parameters):
        lacks_status = ~person("is_citizen_or_legal_immigrant", period)
        if not lacks_status.any():
            return lacks_status

        child = tanf_children(person, period, parameters)
        # A child's one id can name the absent parent only.
        parent = is_parent_of_child_in_spm_unit(
            person, period, child
        ) | lone_parent_by_count(person, period, child)
        filer = person("is_tax_unit_head_or_spouse", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # Federal filing status needs tax rules that start in 2015.
            joint = person.tax_unit("tax_unit_married", period)
        else:
            status = person.tax_unit("filing_status", period)
            joint = status == status.possible_values.JOINT

        # Without a parent ID, use the child's return even when the reported
        # child count defaults to zero. A named parent can live elsewhere.
        unlinked_child = child & ~has_parent_ids(person, period)
        caregiver = parent | person("is_pregnant", period)
        nonparent = entered_nonparent(person, period) & ~person.spm_unit.any(caregiver)
        presumed_parent = (
            claims_unlinked_child(person, period, unlinked_child) & ~nonparent
        )
        responsible = (filer & caregiver) | presumed_parent
        units = person.spm_unit.reference_entity.members_entity_id
        rows = np.arange(person.count)
        spouse = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.tax_unit):
            same_unit = (other >= 0) & (other != rows) & (units[other] == units)
            spouse |= filer & same_unit & joint & responsible[other]

        # KEESM 4111(4) applies in either direction across separate returns.
        head = person("is_household_head", period)
        partner = person("is_unmarried_partner_of_household_head", period)
        parent = parent | presumed_parent
        couple = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.household):
            same_unit = (other >= 0) & (other != rows) & (units[other] == units)
            couple |= (
                same_unit
                & parent[other]
                & ((head & partner[other]) | (partner & head[other]))
            )
        return (child | parent | spouse | couple) & lacks_status
