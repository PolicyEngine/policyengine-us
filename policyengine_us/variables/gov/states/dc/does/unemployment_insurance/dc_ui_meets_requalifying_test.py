from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    meets_prior_amount_test,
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
    claim's. If it is left at zero, the test uses the highest weekly maximum in
    force before the calendar year in which this claim began, because pay of ten
    times that is enough whatever the earlier amount was. A negative
    unemployment_insurance_benefit_year_start_day says that the claim began last
    year. The pay is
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
        maximum = parameters.gov.states.dc.does.unemployment_insurance.wba.max_amount
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        year = period.start.year
        # With no earlier amount entered, the ceiling is the one before the year in
        # which the claim began, so that it stays the same for the whole benefit year.
        began_this_year, began_last_year = (
            meets_prior_amount_test(
                wages, p.requalifying_wba_multiple, prior_wba, maximum, began
            )
            for began in (year, max(year - 1, FIRST_MODELED_YEAR))
        )
        has_requalified = where(start_day < 0, began_last_year, began_this_year)
        return ~has_prior_benefit_year | has_requalified
