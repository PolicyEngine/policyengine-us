from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.oh.odjfs.owf.oh_owf_budget_confirmed import (
    confirmed_budget,
)


class oh_owf_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Ohio OWF grant withheld under the minimum payment rule"
    definition_period = MONTH
    defined_for = "oh_owf_eligible"
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-40"

    def formula_2025_01_01(spm_unit, period, parameters):
        # Earlier payment standards can differ from the county table by cents.
        confirmed = confirmed_budget(spm_unit, period)
        standard = spm_unit("oh_owf_payment_standard", period)
        income = spm_unit("oh_owf_countable_income", period)
        standard_cents = np.round(standard.astype(np.float64) * 100)
        income_cents = np.round(income.astype(np.float64) * 100)
        grant_cents = min_(max_(standard_cents - income_cents, 0), standard_cents)
        p = parameters(period).gov.states.oh.odjfs.owf
        return (
            confirmed
            & (grant_cents >= p.smallest_withheld_grant * 100)
            & (grant_cents < p.minimum_payment * 100)
        )
