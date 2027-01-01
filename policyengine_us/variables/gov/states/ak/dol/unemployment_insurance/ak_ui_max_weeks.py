from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ak_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Alaska UI maximum regular benefit weeks"
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = ("https://www.akleg.gov/basis/statutes.asp#23.20.350",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.duration
        # Divide whole cents: a float32 ratio can land on the wrong side of a threshold.
        wages = whole_cents(claim_wages(person)("ak_ui_base_period_wages", period))
        high = whole_cents(claim_wages(person)("ak_ui_high_quarter_wages", period))
        ratio = np.divide(wages, high, out=np.zeros_like(wages), where=high != 0)
        return np.asarray(p.weeks)[
            np.searchsorted(p.ratio_thresholds, ratio, side="right")
        ]
