from policyengine_us.model_api import *


class unemployment_insurance_prior_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Unemployment insurance weekly benefit amount in the prior benefit year"
    documentation = (
        "The full weekly benefit amount the state set for the claimant's prior "
        "benefit year, before any reduction for earnings; if it changed during "
        "that year, the last amount in effect. The prior benefit year is the "
        "claimant's most recent one before the claim that the state "
        "unemployment insurance inputs describe, under the law of the state "
        "paying that claim. If the state's documentation picks a different "
        "earlier year, as Massachusetts's (ma_ui) does, describe that year. "
        "Leave out a dependents' allowance that the state adds separately, but "
        "keep the full figure where dependents change the weekly benefit amount "
        "itself. Enter it whenever "
        "unemployment_insurance_received_in_prior_benefit_year is true, or "
        "unemployment_insurance_has_prior_benefit_year in a state that uses it: "
        "where a state's test multiplies this amount, a claimant who is subject "
        "to the test and has zero here is ineligible, unless the state's "
        "documentation says otherwise. Alaska, the District of Columbia, Idaho, "
        "Mississippi, Nevada, "
        "South Carolina and, in runs from 2026 on, Utah accept pay sufficient "
        "for every possible prior "
        "amount. For a claim that began last year, by a negative "
        "unemployment_insurance_benefit_year_start_day, Alaska then also needs "
        "unemployment_insurance_benefits_already_paid, and Idaho, Mississippi, "
        "Nevada and South Carolina need the prior amount itself. "
        "Utah also limits the test to six times the new weekly amount, which is "
        "the whole test for such a claim. "
        "A later year without its own value keeps "
        "the last one entered, in the same dollars. A direct input that "
        "PolicyEngine cannot derive from annual data. It has an effect only in "
        "states whose documentation says they use it."
    )
    unit = USD
    definition_period = YEAR
    # The state set this amount for a past benefit year. default_uprating.py
    # keeps it from growing with incomes in later years.
    quantity_type = STOCK
    default_value = 0
