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
        independent_single_tax_unit = person.tax_unit.any(independent_single)
        dependent_children = person("is_tax_unit_dependent", period) & person(
            "is_child_of_tax_head", period
        )
        has_dependent_children = person.tax_unit.sum(dependent_children) > 0

        # 20 U.S.C. § 1070a(a)(2)(D)(ii) requires an independent student to
        # be a parent to qualify for the higher single-parent income limit.
        return where(
            independent_single_tax_unit & ~has_dependent_children,
            limits.INDEPENDENT_NOT_SINGLE,
            limits[household_type],
        )
