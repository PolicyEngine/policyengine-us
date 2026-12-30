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
        # IRC 152(c)(3)(B) waives the age test for permanently and totally disabled individuals.
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-B",
    )

    def formula(person, period, parameters):
        resident = person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        return person("is_irs_qualifying_child", period) & resident
