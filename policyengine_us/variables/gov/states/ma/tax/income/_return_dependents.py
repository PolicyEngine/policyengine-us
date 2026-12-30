from policyengine_us.model_api import where
from policyengine_us.tools.tax_unit_roles import dependents_on_return
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_tests,
)


def return_dependents(person, period, parameters):
    """Return nonfilers and the dependents among them for Massachusetts tax."""
    flagged = person("is_tax_unit_dependent", period)
    # Another person's entry can leave a missing answer false. Identifying
    # the filers resolves that gap, but IRC 152 still governs dependency.
    on_return, _ = dependents_on_return(person, period)
    restored = on_return & ~flagged
    if not restored.any():
        return flagged, flagged

    limits = parameters(period).gov.irs.dependent.ineligible_age
    student = person("is_full_time_student", period)
    age_limit = where(student, limits.student, limits.non_student)
    child = (
        (person("age", period) < age_limit)
        | person("is_permanently_and_totally_disabled", period)
    ) & ~fails_child_relationship_test(person, period)
    elsewhere = person("claimed_as_dependent_on_another_return", period) & ~person(
        "eitc_child_lived_with_taxpayer_more_than_half_year", period
    )
    claimable = ~elsewhere & (
        child | meets_qualifying_relative_tests(person, period, parameters)
    )
    return flagged | restored, flagged | (restored & claimable)
