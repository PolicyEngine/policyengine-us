from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._cents import (
    family_cents,
    half_cents,
)
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    with_linked_families,
)


class fl_tca_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "Florida TCA countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html"
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        # Parent ids can link a family between SPM units (see family_units).
        unit = with_linked_families(spm_unit, period, parameters)
        earned = half_cents(unit("fl_tca_countable_earned_income", period))
        unearned = family_cents(unit, period, "fl_tca_monthly_unearned_income")
        return (earned + 2 * unearned) / 200
