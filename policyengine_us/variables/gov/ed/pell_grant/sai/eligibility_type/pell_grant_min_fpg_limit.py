from policyengine_us.model_api import *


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
        # A supported parent or grandparent still contributes to family
        # size even though the tax unit no longer counts them as a child.
        supported_ancestor = person("is_tax_unit_dependent", period) & person(
            "is_parent_or_grandparent_of_filer_or_spouse", period
        )
        no_children = person.tax_unit("tax_unit_child_dependents", period) == 0
        not_parent = no_children & ~person.tax_unit.any(supported_ancestor)

        independent = (
            household_type == household_type.possible_values.INDEPENDENT_SINGLE
        ) | (household_type == household_type.possible_values.INDEPENDENT_NOT_SINGLE)

        return where(
            independent & not_parent,
            limits.INDEPENDENT_NOT_PARENT,
            limits[household_type],
        )
