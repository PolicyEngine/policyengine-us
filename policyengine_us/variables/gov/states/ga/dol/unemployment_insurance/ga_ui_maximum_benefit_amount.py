from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ga_ui_maximum_benefit_amount(Variable):
    """Benefit-year balance rounded to the nearest full weekly payment."""

    value_type = float
    entity = Person
    label = "Georgia UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ga_ui_monetarily_eligible"
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=68"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ga.dol.unemployment_insurance.mba
        weekly_amount = person("ga_ui_weekly_benefit_amount", period)
        # Whole cents, as the weekly amount reads these wages.
        base_period_cents = whole_cents(person("ga_ui_base_period_wages", period))
        wage_cap = base_period_cents * p.base_period_wages_share / 100
        max_weeks = person("ga_ui_max_weeks", period)
        # Candidate: us-ga:ui-minimum-benefit-duration
        full_weeks = min_(wage_cap / max_(weekly_amount, 1), max_weeks)
        return np.floor(full_weeks + 0.5) * weekly_amount
