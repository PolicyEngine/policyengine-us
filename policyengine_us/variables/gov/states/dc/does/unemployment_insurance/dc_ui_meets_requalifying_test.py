from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class dc_ui_meets_requalifying_test(Variable):
    documentation = """
    Whether a claimant with an earlier benefit year has since "performed
    services for which he received wages for employment as defined in this
    subchapter, in an amount equal to at least 10 times the weekly benefit
    amount for which he qualifies in such last benefit year" (D.C. Code
    § 51-107(c)(2)).

    The model applies the test whether or not the earlier year paid anything. A
    claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the earlier year's, from
    unemployment_insurance_prior_weekly_benefit_amount, and not the new
    claim's. If it is left at zero, a claimant with an earlier year does not
    meet the test. The pay is
    unemployment_insurance_insured_wages_since_prior_benefit_year. Pay from
    work that is not covered does not count. Amounts are compared in whole
    cents.

    A claimant who meets the test keeps all the base-period wages. One who
    falls short loses those received between the end of the earlier base period
    and the start of the earlier year, and the claim rests on the wages left.
    dc_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = (
        "Meets the District of Columbia UI requalifying test for a later benefit year"
    )
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/51-107"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        prior_wba_cents = whole_cents(prior_wba)
        has_requalified = (prior_wba_cents > 0) & reaches_multiple(
            whole_cents(wages), p.requalifying_wba_multiple, prior_wba_cents
        )
        return ~has_prior_benefit_year | has_requalified
