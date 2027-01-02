from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    likely_different_generations,
    listed_parent_child,
    no_parent_entries,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    has_parent_ids,
    linked_child_count,
)


class medicaid_listed_claim_fails(Variable):
    value_type = bool
    entity = Person
    label = "Listed as a dependent, but the claim fails the tax rules"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(1)",
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://uscode.house.gov/us/usc/t26/s152/#d-1-B",
    )
    documentation = (
        "Medicaid excludes a listed adult who fails both tax dependency tests "
        "unless another return's claim is reported or known. "
        "Without links or counts, a possible grandparent aged 12 to 17 years "
        "apart from the listed adult, or a reported partner in that pair at "
        "a wider gap, keeps the original return together. "
        "People aged 19 to 23 without an is_full_time_student entry and people "
        "who share a marital unit stay with the return that lists them. "
        "When marital units are omitted, a parent_1_id link places the parent "
        "and child in separate marital units. "
        "An older child who otherwise qualifies keeps qualifying when "
        "is_permanently_and_totally_disabled is true."
    )

    def formula(person, period, parameters):
        # The MAGI household rules start on January 1, 2014 (42 CFR
        # 435.603(a)(2)). The model computes from FIRST_MODELED_YEAR.
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        student_limit = parameters(period).gov.irs.dependent.ineligible_age.student
        valid = person("is_irs_qualifying_child", period) | person(
            "is_qualifying_relative_dependent", period
        )
        # An answer about another return's claim stands. The return that lists
        # the person isn't another one.
        other_claim = person("claimed_as_dependent_on_another_return", period) | (
            person("medicaid_has_known_claiming_tax_unit", period)
            & (
                person("medicaid_claiming_tax_unit_id", period)
                != person.tax_unit("tax_unit_id", period)
            )
        )
        failed = (
            person("is_tax_unit_dependent", period)
            & ~valid
            & (person("age", period) >= student_limit)
            & (person.marital_unit.nb_persons() == 1)
            & ~other_claim
        )
        if not np.any(failed):
            return failed
        # If two adults have counts left over but neither can account for
        # all unnamed children, splitting the return would arbitrarily
        # choose which children go with which parent. Keep the listed unit.
        unnamed = (
            person("is_tax_unit_dependent", period)
            & person("medicaid_non_filer_child_age_eligible", period)
            & ~has_parent_ids(person, period)
        )
        children = person.tax_unit.sum(unnamed)
        remaining = person("own_children_in_household", period) - linked_child_count(
            person, period
        )
        adult = person("is_tax_unit_head_or_spouse", period) | failed
        ambiguous = (person.tax_unit.sum(adult & (remaining > 0)) > 1) & (
            person.tax_unit.max(adult * remaining) < children
        )
        # Where the age proxy alone could turn partners into successive
        # generations, keep the original household for all three applicants.
        age = person("age", period)
        head_age = person.tax_unit.max(person("is_tax_unit_head", period) * age)
        youngest = person.tax_unit.min(
            where(listed_parent_child(person, period), age, np.inf)
        )
        possible_partners = (
            no_parent_entries(person, period)
            & (np.abs(head_age - age) >= PARENT_AGE_GAP)
            & (age - youngest >= PARENT_AGE_GAP)
            & ~likely_different_generations(person, period)
        )
        return failed & ~ambiguous & ~possible_partners
