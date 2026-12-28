from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


class pell_grant_min_fpg_percent_limit(Variable):
    value_type = float
    unit = "/1"
    entity = Person
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the minimum Pell Grant"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1070a#b_1_C",
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=47",
    )

    def formula(person, period, parameters):
        household_type = person("pell_grant_household_type", period)
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.min_pell_limits
        # Family size includes dependents excluded from the child count
        # solely by relationship. Keep the age, disability and income tests.
        other_dependent = (
            person("is_tax_unit_dependent", period)
            & fails_child_relationship_test(person, period)
            & (
                person("is_qualifying_child_dependent", period)
                | person("is_permanently_and_totally_disabled", period)
                | person("is_qualifying_relative_dependent", period)
            )
        )
        no_children = person.tax_unit("tax_unit_child_dependents", period) == 0
        not_parent = no_children & ~person.tax_unit.any(other_dependent)

        independent = (
            household_type == household_type.possible_values.INDEPENDENT_SINGLE
        ) | (household_type == household_type.possible_values.INDEPENDENT_NOT_SINGLE)

        return where(
            independent & not_parent,
            limits.INDEPENDENT_NOT_PARENT,
            limits[household_type],
        )
