from policyengine_us.model_api import *


def fails_child_relationship_test(person, period):
    """Exclude only recorded relationships that rule out a child."""
    return person("is_parent_or_grandparent_of_filer_or_spouse", period) | ~person(
        "is_related_to_head_or_spouse", period
    )


class is_irs_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying child under the modeled IRS age and relationship tests"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/152#c"
    documentation = """
    IRC 152(c)(2) covers children, siblings and their descendants. The
    relationship flags and parent IDs can rule out ancestors and
    unrelated dependents. Missing links leave the age and disability
    tests unchanged. Programs that compare the child's age to the
    filer's age do so separately.

    For an eligible foster child or a child placed for adoption under
    IRC 152(f)(1), set is_related_to_head_or_spouse to true. For a
    separated filer's brother, sister, niece, nephew or grandchild,
    head_of_household_eligible reads is_in_foster_care in any month
    of the year as evidence of placement.
    """

    def formula(person, period, parameters):
        # IRC 152(c)(3)(B) waives only the age test.
        disabled_dependent = person("is_tax_unit_dependent", period) & person(
            "is_permanently_and_totally_disabled", period
        )
        meets_age_test = (
            person("is_qualifying_child_dependent", period) | disabled_dependent
        )
        return meets_age_test & ~fails_child_relationship_test(person, period)
