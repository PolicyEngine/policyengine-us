from policyengine_us.model_api import *


class pell_grant_max_fpg_percent_limit(Variable):
    value_type = float
    entity = Person
    unit = "/1"
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the maximum Pell Grant"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1070a/#a-2-D",
        "https://uscode.house.gov/us/usc/t20/s1070a/#b-1-A",
        "https://fsapartners.ed.gov/sites/default/files/2025-06/202627StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=8",
    )

    def formula(person, period, parameters):
        household_type = person("pell_grant_household_type", period)
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.max_pell_limits

        independent_single = (
            household_type == household_type.possible_values.INDEPENDENT_SINGLE
        )
        is_parent = person("pell_grant_student_is_parent", period)

        return where(
            independent_single & ~is_parent,
            limits.INDEPENDENT_NOT_SINGLE,
            limits[household_type],
        )
