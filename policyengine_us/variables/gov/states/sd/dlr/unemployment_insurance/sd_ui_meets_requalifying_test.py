from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class sd_ui_meets_requalifying_test(Variable):
    documentation = """
    Whether a claimant with an earlier benefit year "has earned wages in
    insured employment, since the establishment of the individual's previous
    benefit year, in an amount equivalent to at least four times the
    individual's current weekly benefit amount" (SDCL § 61-6-36).

    The model applies the test whether or not the earlier year paid anything. A
    claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the new claim's, worked out from
    all of its base-period wages (sd_ui_weekly_benefit_amount_with_all_wages).
    The test reads neither the earlier year's weekly benefit amount nor pay
    from work that is not insured. Amounts are compared in whole cents. A
    claimant who was paid in the earlier year also needs pay from some work of
    any kind since it began, which sd_ui_monetarily_eligible checks.

    A claimant who meets the test keeps all the base-period wages. As the model
    reads the law, one who falls short loses those earned between the end of
    the earlier claim's base period and the filing of that claim, from
    employers who also paid the claimant in that base period. The claim then
    rests on the wages left. sd_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the South Dakota UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/61-6-36.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        new_wba_cents = whole_cents(
            person("sd_ui_weekly_benefit_amount_with_all_wages", period)
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        has_requalified = (new_wba_cents > 0) & reaches_multiple(
            whole_cents(wages), p.requalifying_wba_multiple, new_wba_cents
        )
        return ~has_prior_benefit_year | has_requalified
