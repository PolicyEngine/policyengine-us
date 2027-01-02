from policyengine_us.model_api import *


class unemployment_insurance_insured_wages_since_prior_benefit_year(Variable):
    value_type = float
    entity = Person
    label = "Insured wages since the prior unemployment insurance benefit year began"
    documentation = (
        "Gross wages for work done after the prior benefit year began, in jobs "
        "covered by unemployment insurance. If the state's documentation gives "
        "another start date, as New York's (ny_ui) does, count from that date. "
        "The prior benefit year is the "
        "claimant's most recent one before the claim that the state "
        "unemployment insurance inputs describe, under the law of the state "
        "paying that claim. If the state's documentation picks a different "
        "earlier year, as Massachusetts's (ma_ui) does, describe that year. "
        "Include part-time wages earned while drawing benefits in that year, "
        "and wages that are also part of the new claim's base period. Leave out "
        "pay for earlier work and self-employment income. Count wages up to the "
        "day the new claim was filed unless the state's documentation gives "
        "another end date, as Alabama's (al_ui) and Massachusetts's (ma_ui) do. "
        "In a state that counts work done after the new claim was filed, if "
        "that work is what meets the test, also count in weeks_unemployed only "
        "the weeks after that. A later year without its own value keeps "
        "the last one entered, in the same dollars. Left at zero, it counts as "
        "no such wages, so a claimant with an earlier benefit year can lose "
        "part or all of the benefit. A direct input that "
        "PolicyEngine cannot derive from annual data. It has an effect only in "
        "states whose documentation says they use it."
    )
    unit = USD
    definition_period = YEAR
    # A running total since a past date, not one year's flow.
    # default_uprating.py keeps it from growing with incomes in later years.
    quantity_type = STOCK
    default_value = 0
