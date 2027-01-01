from policyengine_us.model_api import *


class unemployment_insurance_wages_since_prior_benefit_year(Variable):
    value_type = float
    entity = Person
    label = (
        "Pay from any work since the prior unemployment insurance benefit year began"
    )
    documentation = (
        "Gross pay for all work done after the prior benefit year began, "
        "whether or not unemployment insurance covers the job. It includes the "
        "pay in unemployment_insurance_insured_wages_since_prior_benefit_year; "
        "a state that counts pay from any work reads the larger of the two, "
        "not their sum. The prior benefit year is the claimant's most recent "
        "one before the claim that the state unemployment insurance inputs "
        "describe, under the law of the state paying that claim. If the "
        "state's documentation picks a different earlier year, as Florida's "
        "(fl_ui) does and Arizona's (az_ui) can, describe that year instead. "
        "Include part-time pay earned while drawing benefits in that year, and "
        "pay that is also part of the new claim's base period. Leave out pay "
        "for earlier work, and leave out self-employment income unless the "
        "state's documentation says that it counts. Also leave out any other "
        "pay that the state's documentation says does not count. Count pay up "
        "to the day the new claim was filed unless the state's documentation "
        "gives another end date or says that later work counts. A later year "
        "without its own value keeps the last one entered, in the same "
        "dollars. Left at zero, it counts as no such pay, so a claimant with "
        "an earlier benefit year can lose part or all of the benefit. "
        "A direct input that PolicyEngine cannot derive from annual "
        "data. It has an effect only in states whose documentation says they "
        "use it."
    )
    unit = USD
    definition_period = YEAR
    # A running total since a past date, not one year's flow.
    # default_uprating.py keeps it from growing with incomes in later years.
    quantity_type = STOCK
    default_value = 0
