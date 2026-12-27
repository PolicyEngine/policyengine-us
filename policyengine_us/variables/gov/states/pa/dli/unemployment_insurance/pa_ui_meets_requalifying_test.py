from policyengine_us.model_api import *


class pa_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Pennsylvania UI requalifying test for a later benefit year"
    documentation = """
    The Pennsylvania Unemployment Compensation Law § 4(w)(2) test for a later
    benefit year. An application "filed after the termination of a preceding
    benefit year" is not valid unless the claimant has, "subsequent to the
    beginning of such preceding benefit year and prior to the filing of such
    application, worked and earned wages in 'employment' as defined in this act
    in an amount equal to or in excess of six (6) times his weekly benefit rate
    in effect during such preceding benefit year."

    The test applies whether or not the earlier year paid anything. A claimant
    with no earlier benefit year, the default, meets it whatever the other
    inputs say. An earlier benefit year had a weekly benefit rate, so a prior
    rate of zero fails the test. Wages are compared in whole cents. pa_ui says
    what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=1936&ActNum=0001.&SessInd=2#page=18"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.eligibility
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
