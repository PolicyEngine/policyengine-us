from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)


class wa_wccc_high_school_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent attending high school or qualifying equivalency training for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Count known parents, then a known parent's co-resident spouse unless "
        "at least 15 years younger, then the head claiming an eligible child "
        "whose parents are not both named. When the SPM unit has no known "
        "parent, count tax heads and spouses too. For an otherwise unidentified "
        "parent, such as an unmarried father in school, enter the pupil's "
        "own_children_in_household or the child's second parent ID. Name both "
        "parents to distinguish an aunt, uncle or grown sibling claiming the child."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0015",
        "https://www.law.cornell.edu/cfr/text/45/98.2",
        "https://www.law.cornell.edu/uscode/text/26/152#c_4_C",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
        parent = person("is_parent", year)
        age = person("age", year)
        fallback = ~person.spm_unit.any(parent) & person(
            "is_tax_unit_head_or_spouse", year
        )
        caregiver = parent | fallback
        # Impute high school from K-12 attendance starting at typical ninth
        # grade age. This is not a statutory minimum. Callers can supply
        # wa_wccc_high_school_parent directly when actual status is known.
        typical_ninth_grade_age = 14
        k12 = person("is_in_k12_school", year)
        secondary = person("is_in_secondary_school", year)
        high_school = k12 & ((age >= typical_ninth_grade_age) | secondary)
        if period.start.year < FIRST_MODELED_YEAR:
            # Child eligibility and equivalency age limits are unavailable.
            return caregiver & high_school
        # Without tax roles a grown child can look like a parent's spouse.
        spouse = person("ssi_co_resident_spouse_index", year)
        spouse_of_parent = (
            (spouse >= 0) & parent[spouse] & (age[spouse] - age < PARENT_AGE_GAP)
        )
        # A claim can identify a second parent even when the first is known.
        claiming_head = False
        if period.start.year >= FIRST_MODELED_YEAR:
            # The age limits for eligible children have no value before then.
            missing_parent = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            child = person("wa_wccc_eligible_child", period)
            claiming_head = person("is_tax_unit_head", year) & person.tax_unit.any(
                child & missing_parent
            )
        caregiver = caregiver | spouse_of_parent | claiming_head
        equivalency = ~k12 & secondary & (age <= p.equivalency_age_limit)
        return caregiver & (high_school | equivalency)
