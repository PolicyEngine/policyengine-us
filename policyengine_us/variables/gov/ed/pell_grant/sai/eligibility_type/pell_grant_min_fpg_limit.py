from policyengine_us.model_api import *


class pell_grant_min_fpg_percent_limit(Variable):
    value_type = float
    unit = "/1"
    entity = Person
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the minimum Pell Grant"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t20/s1070a/#b-1-C",
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=47",
    )

    def formula(person, period, parameters):
        household_type = person("pell_grant_household_type", period)
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.min_pell_limits

        independent = (
            household_type == household_type.possible_values.INDEPENDENT_SINGLE
        ) | (household_type == household_type.possible_values.INDEPENDENT_NOT_SINGLE)
        is_parent = person("pell_grant_student_is_parent", period)

        return where(
            independent & ~is_parent,
            limits.INDEPENDENT_NOT_PARENT,
            limits[household_type],
        )
