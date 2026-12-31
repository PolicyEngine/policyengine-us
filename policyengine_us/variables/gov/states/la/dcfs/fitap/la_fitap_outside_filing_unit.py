from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    possible_parent,
)


class la_fitap_outside_filing_unit(Variable):
    value_type = bool
    entity = Person
    label = "Adult outside the Louisiana FITAP filing unit"
    definition_period = MONTH
    defined_for = StateCode.LA
    documentation = (
        "True for a person of 19 or more whom the entries rule out as the parent "
        "of every child in the family, unless that person is married to somebody "
        "who may be the parent. Parent ids settle it. Without them the model takes "
        "nobody less than 12 years older than a child for its parent, unless that "
        "person is marked as a parent or counts own children whom no id names. "
        "Otherwise the person counts in the filing unit. SSI recipients are left "
        "out by la_fitap_ssi_recipient_excluded."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1203",
        # C-120-FITAP, effective October 1, 2017.
        "https://public.powerdms.com/LADCFS/documents/398424",
    )

    def formula_2018_01_01(person, period, parameters):
        year = period.this_year
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age", year)
        student = person("is_in_secondary_school", period)
        child = age < where(student, limit.student, limit.non_student)
        # Someone of 18 may be a pupil whose school isn't entered.
        grown = age >= limit.student

        first, second = co_resident_parent_indices(person, year)
        parent_1 = person("parent_1_id", year)
        parent_2 = person("parent_2_id", year)
        both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        own_row = np.arange(person.count)

        def names(rows, parents):
            return (first[rows] == parents) | (second[rows] == parents)

        parent = np.zeros(person.count, dtype=bool)
        may_be_parent = np.zeros(person.count, dtype=bool)
        for row in group_member_indices(person.spm_unit):
            is_child = (row >= 0) & child[row]
            sibling = ((first >= 0) & names(row, first)) | (
                (second >= 0) & names(row, second)
            )
            grandparent = ((first[row] >= 0) & names(first[row], own_row)) | (
                (second[row] >= 0) & names(second[row], own_row)
            )
            # The model assumes a 12-year parent age gap. Louisiana sets no such limit.
            too_young = age < age[row] + PARENT_AGE_GAP
            parent |= is_child & names(row, own_row)
            may_be_parent |= is_child & ~(
                both_named[row] | sibling | grandparent | too_young
            )

        # A parent whose own children no id names may be the parent of any child
        # here, unless ids name both parents of every child.
        may_be_parent |= possible_parent(person, year) & person.spm_unit.any(
            child & ~both_named
        )
        outside = grown & ~parent & ~may_be_parent
        # The legal stepparent and a caretaker's spouse belong to the unit.
        spouse = person("ssi_co_resident_spouse_index", year)
        outside &= ~((spouse >= 0) & ~outside[spouse])
        # Without a parent at home a relative may be the caretaker.
        caretaker_stays = person.spm_unit.any((grown | parent) & ~outside)
        return (
            outside
            & person.spm_unit.any(child)
            & caretaker_stays
            & ~person("la_fitap_ssi_recipient_excluded", period)
        )
