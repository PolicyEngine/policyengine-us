from policyengine_us.model_api import *


class pell_grant_max_fpg_percent_limit(Variable):
    value_type = float
    entity = Person
    unit = "/1"
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the maximum Pell Grant"
    reference = "https://uscode.house.gov/us/usc/119-136/t20/s1070a/"

    def formula(person, period, parameters):
        household_type = person("pell_grant_household_type", period)
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.max_pell_limits

        independent_single = (
            household_type == household_type.possible_values.INDEPENDENT_SINGLE
        )
        has_dependents = person.tax_unit("tax_unit_dependents", period) > 0

        # 20 U.S.C. § 1070a(a)(2)(D)(ii) requires an independent student to
        # be a parent to qualify for the higher single-parent income limit.
        return where(
            independent_single & ~has_dependents,
            limits.INDEPENDENT_NOT_SINGLE,
            limits[household_type],
        )
