from policyengine_us.model_api import *


class al_ssp_gross_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Alabama SSP non-SSI monthly gross income ceiling"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=26",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-4-Public-Assistance-Payment-Manual.pdf#page=24",
    )
    documentation = (
        "Supply the applicable Alabama Medicaid Agency ceiling for a month "
        "outside 1995 and 2021. Zero indicates no supplied ceiling."
    )

    def formula_1995_01_01(person, period, parameters):
        p = parameters(period).gov.states.al.dhr.ssp.gross_income_limit
        couple = person("al_ssp_non_ssi_couple", period)
        arrangement = person("ssi_state_supplement_living_arrangement", period)
        reduced = arrangement == arrangement.possible_values.ANOTHER_PERSONS_HOUSEHOLD
        return where(
            couple,
            where(reduced, p.couple_reduced, p.couple),
            where(reduced, p.individual_reduced, p.individual),
        )
