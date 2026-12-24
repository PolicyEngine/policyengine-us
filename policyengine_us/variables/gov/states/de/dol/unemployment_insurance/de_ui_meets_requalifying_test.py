from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class de_ui_meets_requalifying_test(Variable):
    documentation = """
    Whether a claimant with an earlier benefit year "had become newly employed
    and had been paid wages in such new employment equal to not less than 10
    times the individual's new weekly benefit amount" after the day the earlier
    claim was filed (19 Del. C. § 3315(6)b.).

    The model applies the test whether or not the earlier year paid anything. A
    claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the new claim's, worked out from
    all of its base-period wages (de_ui_weekly_benefit_amount_with_all_wages).
    The test reads neither the earlier year's weekly benefit amount nor pay
    from work that is not insured. Amounts are compared in whole cents. A
    claimant who was paid in the earlier year also needs pay from some work of
    any kind since it began, which de_ui_monetarily_eligible checks.

    A claimant who meets the test keeps all the base-period wages. One who
    falls short loses those paid after the earlier base period and before the
    day the earlier claim was filed, and the claim rests on the wages left.
    de_ui says what to enter.
    """

    value_type = bool
    entity = Person
    label = "Meets the Delaware UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = "https://delcode.delaware.gov/title19/c033/sc02/index.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.eligibility
        multiple = p.requalifying_wba_multiple
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        # Reading de_ui_weekly_benefit_amount here would loop: it depends on this test.
        new_wba = person("de_ui_weekly_benefit_amount_with_all_wages", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        has_requalified = (multiple * new_wba > 0) & reaches_multiple(
            whole_cents(wages), multiple, whole_cents(new_wba)
        )
        return ~has_prior_benefit_year | has_requalified
