from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    meets_prior_amount_test,
)


class id_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Idaho UI requalifying test for a later benefit year"
    documentation = """
    The Idaho Code § 72-1366(16) test for a later benefit year: "No claimant is
    eligible to receive benefits in two (2) successive benefit years unless,
    after the beginning of the first benefit year during which he received
    benefits, he performed service and earned an amount equal to no less than
    six (6) times the weekly benefit amount established during the first
    benefit year."

    A claimant not paid in the prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the prior year's,
    not the new claim's. If the earlier amount is missing, use the
    highest maximum in force before this calendar year. A claim that began last
    year (a negative start day) then fails the test. Pay from any work counts,
    so the test reads the larger of the insured-wages and any-work inputs.
    Amounts are compared in whole cents. id_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1366/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        pay = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        maximum = parameters.gov.states.id.dol.unemployment_insurance.wba.maximum
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        has_requalified = meets_prior_amount_test(
            pay,
            p.requalifying_wba_multiple,
            prior_wba,
            maximum,
            period.start.year,
            start_day=start_day,
        )
        return ~paid_in_prior_benefit_year | has_requalified
