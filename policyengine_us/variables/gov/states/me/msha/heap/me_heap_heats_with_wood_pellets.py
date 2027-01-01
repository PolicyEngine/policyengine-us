from policyengine_us.model_api import *


class me_heap_heats_with_wood_pellets(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.ME
    label = "Maine HEAP household heats primarily with wood pellets"
    documentation = (
        "Whether the household's primary heating fuel is wood pellets, which "
        "have their own Fuel Source row in the Maine HEAP points matrix. "
        "heating_type has no pellet value, so a pellet household reports WOOD "
        "(with its pellet bill in wood_expense) or OTHER (with its bill in "
        "other_heating_fuel_expense) and sets this input. "
        "It is ignored for any other heating_type."
    )
    reference = (
        "https://liheapch.acf.gov/docs/2026/benefits-matricies/ME_BenefitMatrix_2026.pdf#page=2",
        "https://www.mainehousing.org/docs/default-source/msha-rules/ch24-home-energy-assistance-program-rule.pdf#page=16",
    )
