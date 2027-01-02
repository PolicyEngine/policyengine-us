from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    claimed_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)


def annualized_energy_relief(person, year, parameters):
    """Twelve times the lump sum, only for its payee in the month of receipt."""
    received = person("ak_energy_relief_received_in_medicaid_assessment_month", year)
    if not received.any():
        return np.zeros(person.count)
    relief = one_time_energy_relief(person, year, parameters)
    # Restore cents in 64 bits before converting to an annual rate.
    return received * np.round(relief.astype(np.float64), 2) * MONTHS_IN_YEAR


def without_resident_parent(person, period):
    """Conclusive evidence against parental membership for a split-return spouse."""
    spouse = claimed_spouse_index(person, period)
    split = spouse >= 0
    if not np.any(split):
        return split
    first, second = co_resident_parent_indices(person, period)
    named = has_parent_ids(person, period)
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    absent = (
        (parent_1 != 0)
        & (parent_2 != 0)
        & (parent_1 != parent_2)
        & (first < 0)
        & (second < 0)
    )
    # With no IDs of one's own, require both in-laws to account for all
    # reported children and rule out any other adult who could be a parent.
    count = person("own_children_in_household", period)
    exhausted = (count > 0) & (count == linked_child_count(person, period))
    unit = person.tax_unit.reference_entity.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", period)
    left, right = first[spouse], second[spouse]
    in_law = (
        ~named
        & (left >= 0)
        & (right >= 0)
        & exhausted[left]
        & exhausted[right]
        & (
            (filer[left] & (unit[left] == unit))
            | (filer[right] & (unit[right] == unit))
        )
    )
    if np.any(split & in_law):
        age = person("age", period)
        for member in household_member_indices(person):
            alternative = (
                (member >= 0)
                & (member != spouse)
                & (member != left)
                & (member != right)
                & (age[member] >= age + PARENT_AGE_GAP)
            )
            in_law &= ~alternative
    return split & (absent | in_law)


class medicaid_household_income_member(Variable):
    value_type = float
    entity = Person
    label = "Countable person income for Medicaid MAGI household income"
    unit = USD
    documentation = (
        "The person's MAGI-based income including annualized Alaska energy "
        "relief in the indicated receipt month (42 CFR 435.603(e)(1)), as counted in "
        "another member's household, or zero if 42 CFR 435.603(d)(2)(i) "
        "excludes it: for a child in a parent's household, or a dependent of any age on a "
        "parent's return, who need not file. For spouses claimed separately, "
        "a dependent under 19 who need not file contributes income only if "
        "two distinct named parents are absent or both of the spouse's parents "
        "have accounted for every child and no other parent is possible. "
        "New York students aged 19 and 20 who name a resident parent need a "
        "resident parent or step parent who uses non-filer rules, or a claim "
        "on a parent's filed return. "
        "Countable income can be negative. "
        "medicaid_household_income floors the household's total."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)"

    def formula(person, period, parameters):
        limit = parameters(period).gov.hhs.medicaid.household.child_age_limit
        in_parents_household = person("age", period) < limit.non_student
        # A dependent on a parent's filed return is in that parent's household.
        # Who files can't be worked out before the first modeled year.
        if period.start.year >= FIRST_MODELED_YEAR:
            # The same parents as in the household's size, so that a step
            # parent or a parent shown by a child count has the student too.
            first, second = medicaid_parent_indices(person, period)
            non_filer = person("medicaid_uses_non_filer_rules", period)
            files = person("is_tax_unit_head_or_spouse", period) & person.tax_unit(
                "medicaid_expects_to_file", period
            )
            tax_unit_id = person.tax_unit("tax_unit_id", period)
            claimant = person("medicaid_claiming_tax_unit_id", period)
            known = person("medicaid_has_known_claiming_tax_unit", period)
            # Without an entered claimant, the student's own return tells.
            unit = person.tax_unit.reference_entity.members_entity_id
            dependent = person("is_tax_unit_dependent", period)

            def counts_the_student(parent):
                same_return = dependent & (unit[parent] == unit)
                claims = where(known, tax_unit_id[parent] == claimant, same_return)
                return (parent >= 0) & (non_filer[parent] | (files[parent] & claims))

            in_parents_household &= ~without_resident_parent(person, period)
            # 42 CFR 435.603(d)(2)(i) requires membership in a parent's
            # household. An independent spouse without a resident parent
            # counts even below the married-filing-separately threshold.
            status = person.tax_unit("filing_status", period)
            independent = (
                in_parents_household
                & ~person("medicaid_is_tax_dependent", period)
                & person("is_tax_unit_head", period)
                & (status == status.possible_values.SEPARATE)
                & (first < 0)
                & (second < 0)
            )
            if independent.any():
                independent &= person.tax_unit(
                    "files_apart_from_resident_spouse", period
                )
                # Keep the proxy if another adult could be an unnamed parent.
                marriage = person.marital_unit.reference_entity.members_entity_id
                age = person("age", period)
                for member in household_member_indices(person):
                    independent &= ~(
                        (member >= 0)
                        & (marriage[member] != marriage)
                        & (age[member] >= age + PARENT_AGE_GAP)
                    )
                in_parents_household &= ~independent
            in_parents_household |= person(
                "medicaid_non_filer_child_age_eligible", period
            ) & (counts_the_student(first) | counts_the_student(second))
            in_parents_household |= (
                person("medicaid_claimed_by_parent_in_tax_unit", period)
                & person.tax_unit("medicaid_expects_to_file", period)
                & ~person("medicaid_has_known_claiming_tax_unit", period)
            )
        excluded = in_parents_household & ~person(
            "medicaid_person_is_required_to_file", period
        )

        income = person("medicaid_magi_person", period) + annualized_energy_relief(
            person, period, parameters
        )
        return where(excluded, 0, income)
