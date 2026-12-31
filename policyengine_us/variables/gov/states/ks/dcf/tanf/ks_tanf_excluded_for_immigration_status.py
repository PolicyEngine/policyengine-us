import numpy as np

from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def tanf_children(person, period, parameters):
    # Apply the same child definition before the federal series starts.
    age_date = max(str(period.start), "2010-07-01")
    p = parameters(age_date).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period)
    return person("age", period) < where(student, p.student, p.non_student)


def parent_of_child(person, period, child):
    parent = is_parent_of_child_in_spm_unit(person, period, child)
    # A child may name only the parent who lives elsewhere. The only adult at
    # home who enters a child of their own is then the other parent.
    only_adult = ~child & (person.spm_unit.sum(~child) == 1)
    return parent | (
        only_adult & person.spm_unit.any(child) & possible_parent(person, period)
    )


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


class ks_tanf_excluded_for_immigration_status(Variable):
    value_type = bool
    entity = Person
    label = "Mandatory member excluded from Kansas TANF for immigration status"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4110.htm#4111",
        "https://content.dcf.ks.gov/ees/keesm/soc_rev_51_11-11.html",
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
        parent = parent_of_child(person, period, child)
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
        # Revision 51 added partners on November 1, 2011, so 2012 is the first
        # full year with the rule.
        head = person("is_household_head", period)
        partner = person("is_unmarried_partner_of_household_head", period) & (
            period.start.year >= 2012
        )
        parent = parent | presumed_parent
        # A relative can claim a child whose parent lives here too. The partner
        # rule follows a parent named by ID or the only possible parent.
        linked_child = child & has_parent_ids(person, period)
        named = is_parent_of_child_in_spm_unit(person, period, linked_child)
        partnered = parent & (named | (person.spm_unit.sum(parent) == 1))
        couple = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.household):
            same_unit = (other >= 0) & (other != rows) & (units[other] == units)
            couple |= (
                same_unit
                & partnered[other]
                & ((head & partner[other]) | (partner & head[other]))
            )
        return (child | parent | spouse | couple) & lacks_status
