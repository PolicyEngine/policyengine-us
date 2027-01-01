from policyengine_us.model_api import *


class ny_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the New York UI work requirement for a later claim"
    documentation = """
    The N.Y. Labor Law § 527(6) work requirement for a later claim: "An
    individual who has filed a previous valid original claim pursuant to this
    section must have worked in employment and been paid remuneration for such
    work since the beginning of such previous claim in an amount equal to at
    least ten times the claimant's weekly benefit rate in order to be able to
    file a subsequent valid original claim."

    The test applies whether or not the earlier claim paid anything. The law
    does not say which claim's weekly benefit rate to use. The model uses the
    earlier claim's, which is the model's choice. A claimant with no earlier
    claim, the default, meets it whatever the other inputs say. An earlier
    valid claim had a weekly benefit rate, so a prior rate of zero fails the
    test. Wages are compared in whole cents. ny_ui says what to enter and why
    the earlier claim's rate is used.
    """
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/LAB/527"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        )
        # Multiply before rounding, so that no rounding error is multiplied.
        threshold = p.requalifying_wba_multiple * prior_wba.astype(np.float64)
        threshold_cents = np.round(threshold * 100)
        wage_cents = np.round(wages.astype(np.float64) * 100)
        has_requalified = (threshold_cents > 0) & (wage_cents >= threshold_cents)
        return ~has_prior_benefit_year | has_requalified
