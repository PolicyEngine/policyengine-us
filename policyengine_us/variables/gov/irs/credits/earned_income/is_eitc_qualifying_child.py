from policyengine_us.model_api import *


class is_eitc_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Is an EITC qualifying child before the identification requirement"
    documentation = """
    Whether a tax unit dependent is a qualifying child under IRC 32(c)(3)(A),
    which applies the IRC 152(c) qualifying-child definition. The taxpayer
    identification number requirement of IRC 32(c)(3)(D) is applied by each
    credit, because some states accept an ITIN where the federal credit
    requires a Social Security number.
    """
    definition_period = YEAR
    reference = (
        # IRC 32(c)(3)(A) applies the IRC 152(c) qualifying-child definition.
        "https://uscode.house.gov/us/usc/t26/s32/#c-3-A",
        # IRC 152(c)(2) is the relationship test.
        "https://uscode.house.gov/us/usc/t26/s152/#c-2",
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-A",
        # IRC 152(c)(3)(B) waives the age test for permanently and totally disabled individuals.
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-B",
    )

    def formula(person, period, parameters):
        resident = person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        eligible = person("is_irs_qualifying_child", period) & resident
        age = person("age", period)
        p = parameters(period).gov.irs.dependent.ineligible_age
        # An age-only override can establish qualification without supplying
        # ages (the default age is outside both ordinary child age limits).
        compare_age = (
            eligible
            & (age < p.student)
            & ~person("is_permanently_and_totally_disabled", period)
        )
        if not compare_age.any():
            return eligible
        # Section 152(c)(3)(A) lets the spouse's age count on a joint return.
        # A spouse in the same tax unit files jointly here, and a spouse with
        # a separate return has a tax unit of their own.
        filer = person("is_tax_unit_head_or_spouse", period)
        oldest = person.tax_unit.max(where(filer, age, -1))
        return eligible & (~compare_age | (oldest < 0) | (age < oldest))
