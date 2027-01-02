from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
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
    """Return parents and spouses, and whether to restrict adult earnings."""
    year = period.this_year
    minor = person("is_child", year)
    # FSU §4.1 asks for the parents of the children who need the care.
    eligible = person("is_ar_sra_age_eligible", period)
    days = person("childcare_attending_days_per_month", year)
    # A personal bill or schedule can establish care when days are blank.
    # A family bill alone cannot, and explicit zero days rule out care.
    charge = person("pre_subsidy_childcare_expenses", year)
    own = reported(person, "pre_subsidy_childcare_expenses", year)
    schedule = (
        (person("childcare_hours_per_day", year) > 0)
        | (person("childcare_days_per_week", year) > 0)
        | (person("childcare_hours_per_week", year) > 0)
    )
    paid_care = ~reported(person, "childcare_attending_days_per_month", year) & (
        (own & (charge > 0)) | (schedule & ~(own & (charge <= 0)))
    )
    child = eligible & ((days > 0) | paid_care)
    first, second = co_resident_parent_indices(person, year)
    unlinked_child = child & (first < 0) & (second < 0)
    custodian = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        unlinked_child
    )
    # Parent IDs explain some of a person's own children, such as a grown daughter.
    own_children = person("own_children_in_household", year)
    linked_parent = linked_child_count(person, year, child) > 0
    parent = ~minor & (
        linked_parent | (own_children > linked_child_count(person, year)) | custodian
    )
    raises_child = ~minor & person.marital_unit.any(parent)
    linked = person.spm_unit.any(linked_parent & ~minor)
    # A nonzero ID for a parent living elsewhere closes that slot. With
    # only one ID, the other adult may be a parent even on a separate return.
    open_slot = child & (
        ((first >= 0) & (person("parent_2_id", year) == 0))
        | ((second >= 0) & (person("parent_1_id", year) == 0))
    )
    # A parent flag identifies the missing parent only if there is just
    # one possible child. The attendee can be an adult at age 18.
    # A reported count exceeding the links already established parenthood
    # above. Otherwise a parent flag cannot add another child to that count.
    possible_parent = (
        ~minor
        & ~raises_child
        & ~child
        & person.spm_unit.any(open_slot)
        & ~reported(person, "own_children_in_household", year)
    )
    parent_answer = reported(person, "is_parent", year)
    is_parent = person("is_parent", year)
    marked = (
        possible_parent
        & (person.spm_unit.sum(minor | child) == 1)
        & (linked_child_count(person, year) == 0)
        & parent_answer
        & is_parent
    )
    unresolved = (
        possible_parent & ~person.spm_unit.any(marked) & (~parent_answer | is_parent)
    )
    # A filer claiming another age-eligible child still counts if they
    # may also be the parent of the child in care (FSU §§4.1, 4.3.6).
    other_child = minor & eligible
    claims_other = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        other_child & (first < 0) & (second < 0)
    )
    unnamed_parent = child & (
        (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    )
    may_share = (
        ~minor
        & ~raises_child
        & ~child
        & person.spm_unit.any(unnamed_parent)
        & ~reported(person, "own_children_in_household", year)
        & ~person.spm_unit.any(marked)
        & (~parent_answer | is_parent)
    )
    other_parent = may_share & (
        (linked_child_count(person, year, other_child) > 0) | claims_other
    )
    raises_child = raises_child | marked | other_parent
    filer = person("is_tax_unit_head_or_spouse", year)
    joint = (
        filer
        & person.tax_unit.any(linked_parent & filer)
        & (linked_child_count(person, year, linked_parent) == 0)
    )
    return raises_child, linked & ~unresolved & ~joint


class ar_sra_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas SRA countable income"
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
        is_adult = person("age", period.this_year) >= p.eligibility.adult_age_threshold
        if p.in_effect:
            raises_child, restrict_earnings = _raises_child(person, period)
        per_person_income = 0
        for source in p.income.sources:
            income = person(source, period)
            # FSU §§4.1, 4.3.1. Keep the adult earnings fallback in units
            # without a linked parent or with an unresolved second adult.
            if p.in_effect and source in (
                "employment_income",
                "self_employment_income",
            ):
                income = where(restrict_earnings & ~raises_child, 0, income)
            per_person_income = per_person_income + income
        if p.in_effect:
            for source in OTHER_BUSINESSES:
                # A loss in one source cannot offset another source's income.
                profit = max_(person(source, period), 0)
                per_person_income = per_person_income + where(raises_child, profit, 0)
        return spm_unit.sum(per_person_income * is_adult)
