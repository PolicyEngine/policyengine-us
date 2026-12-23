from policyengine_us.model_api import *


class mi_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Michigan UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.michigan.gov/-/media/Project/Websites/leo/Documents/UIA/Claimant-Forms/UIA-1901.pdf?rev=e112a0920d5447f38668bcbf19429f04#page=12",
    )
    defined_for = StateCode.MI

    def formula_2026(person, period, parameters):
        # § 27(b)(1): 4.1% of high-quarter wages plus the dependency
        # allowance, rounded down to whole dollars and subject to the cap.
        # The effective minimum follows from monetary eligibility rather
        # than a separate statutory minimum dollar amount.
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.wba
        high_quarter_wages = max_(person("mi_ui_high_quarter_wages", period), 0)
        allowance = person("mi_ui_dependent_allowance", period)
        # Both inputs are held in single precision, so go back to whole cents
        # before taking a percentage and rounding down.
        wages_cents = np.round(high_quarter_wages.astype(np.float64) * 100)
        allowance_cents = np.round(allowance.astype(np.float64) * 100)
        raw_cents = wages_cents * p.high_quarter_wages_rate + allowance_cents
        raw_wba = np.round(raw_cents, 6) / 100
        return np.floor(min_(raw_wba, p.max_amount))
