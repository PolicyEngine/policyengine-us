from policyengine_us.model_api import *


class main_home_in_us_more_than_half_year(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Main home in the United States for more than half the year"
    documentation = (
        "Whether the return meets the main home test for the childless EITC. "
        "The United States includes the 50 states and D.C. Military personnel "
        "stationed outside the United States on extended active duty count as "
        "living in the United States. Supply this value when the current "
        "household address does not reflect residence during the year."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/32#c_1_A_ii_I",
        "https://www.irs.gov/pub/irs-prior/p596--2021.pdf#page=19",
    )

    def formula(tax_unit, period, parameters):
        state = tax_unit.household("state_code", period)
        return ~(
            (state == StateCode.PR)
            | (state == StateCode.GU)
            | (state == StateCode.MP)
            | (state == StateCode.VI)
        )
