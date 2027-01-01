from policyengine_us.model_api import *


class co_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Colorado UI requalifying test for a later benefit year"
    documentation = """
    The C.R.S. § 8-73-107(2) test for a later benefit year: "An individual who
    has received compensation during the individual's benefit year is required
    to have worked for an employer as defined in section 8-70-113 since the
    beginning of such year and to have earned at least two thousand dollars as
    remuneration for such employment in order to qualify for compensation in
    the next benefit year."

    A claimant not paid in a prior benefit year, the default, meets the test
    whatever the other inputs say, and so does one whose earlier year paid
    nothing. The amount is flat, so the test reads neither year's weekly
    benefit amount. Wages are compared in whole cents. co_ui says what to
    enter.
    """
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://olls.info/crs/crs2026-title-08.pdf#page=1334"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        wage_cents = np.round(wages.astype(np.float64) * 100).astype(int)
        required_cents = np.round(p.requalifying_wages * 100).astype(int)
        return ~paid_in_prior_benefit_year | (wage_cents >= required_cents)
