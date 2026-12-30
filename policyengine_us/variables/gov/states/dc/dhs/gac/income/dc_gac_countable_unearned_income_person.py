from policyengine_us.model_api import *


def recurring_workers_compensation(person, period):
    compensation = person("workers_compensation", period)
    lump_sum = person("dc_gac_workers_compensation_lump_sum", period)
    return max_(compensation - lump_sum, 0)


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

    def formula_1999_04_20(person, period, parameters):
        return recurring_workers_compensation(person, period)

    def formula_2001_01_01(person, period, parameters):
        shared_income = person("dc_tanf_gross_unearned_income", period)
        rental_income = person("rental_income", period)
        income_excluding_rental_losses = shared_income - min_(rental_income, 0)
        recurring_compensation = recurring_workers_compensation(person, period)
        # The shared TANF list does not include railroad annuities.
        railroad = person("railroad_benefits_excluding_lump_sums", period)
        return (
            max_(income_excluding_rental_losses, 0) + recurring_compensation + railroad
        )
