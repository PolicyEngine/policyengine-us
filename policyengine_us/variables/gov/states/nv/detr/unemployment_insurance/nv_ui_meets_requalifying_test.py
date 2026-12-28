from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    meets_prior_amount_test,
)


class nv_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Nevada UI requalifying test for a later benefit year"
    documentation = """
    The NRS 612.375(1) test for a later benefit year: "No person may receive
    benefits in a benefit year unless, after the beginning of the next
    preceding benefit year during which the person received benefits, he or
    she performed service, whether or not in "employment" as defined in this
    chapter and earned remuneration for that service in an amount equal to not
    less than 3 times his or her basic weekly benefit amount as determined for
    the next preceding benefit year."

    A claimant not paid in an earlier benefit year, the default, meets the
    test whatever the other inputs say. The amount multiplied is the earlier
    year's, not the new claim's. If the earlier amount is missing, use the
    highest maximum in force before this calendar year. A claim that began last
    year (a negative start day) then fails the test. Pay from any work
    counts, so the test reads the larger of the insured-wages and any-work
    inputs. Amounts are compared in whole cents. nv_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.eligibility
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
        maximum = parameters.gov.states.nv.detr.unemployment_insurance.wba.max_amount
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
