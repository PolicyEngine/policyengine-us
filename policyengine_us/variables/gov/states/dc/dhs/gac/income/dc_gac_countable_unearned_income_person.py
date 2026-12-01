from policyengine_us.model_api import *


class dc_gac_countable_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "DC General Assistance for Children (GAC) unearned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(g)",
    )
    defined_for = "dc_gac_eligible_child"

    def formula(person, period, parameters):
        return person("dc_tanf_gross_unearned_income", period)

    def formula_2001_01_01(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.gac.income.sources
        unearned_income = add(
            person,
            period,
            ["dc_tanf_gross_unearned_income", *p.additional_unearned],
        )
        return max_(unearned_income, 0)
