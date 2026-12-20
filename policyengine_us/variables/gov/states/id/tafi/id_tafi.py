from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.id.tafi.income.id_tafi_countable_earned_income import (
    _recover_monthly_f64,
)
from policyengine_us.variables.gov.states.id.tafi.income.id_tafi_grant_standard import (
    _countable_earned_f64,
    _id_tafi_grant_standard_f64,
)


class id_tafi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho Temporary Assistance for Families in Idaho (TAFI)"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 248, 252 (7-1-98), 254 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=20",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=22",
    )
    defined_for = "id_tafi_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        # Read id_tafi_grant_standard unconditionally for branch invalidation
        # and override/reform propagation, but evaluate in exact float64 when
        # unreformed so float32 storage never rounds $9.9999996 up to $10.
        raw_grant_standard = spm_unit("id_tafi_grant_standard", period)
        system = spm_unit.simulation.tax_benefit_system
        if has_input_for_period(
            spm_unit.simulation, "id_tafi_grant_standard", period
        ) or reform_changed_variable(system, "id_tafi_grant_standard", period):
            grant_standard = _recover_monthly_f64(
                raw_grant_standard, spm_unit, "id_tafi_grant_standard", period
            )
        else:
            # Reuse Core's own StateCode.ID eligibility variable (ID) so
            # state_code_str inputs match defined_for = StateCode.ID identically.
            in_idaho = spm_unit.household("ID", period)
            grant_standard = where(
                in_idaho,
                _id_tafi_grant_standard_f64(spm_unit, period, parameters),
                0.0,
            )
        has_earned_income = _countable_earned_f64(spm_unit, period, parameters) > 0
        rounded_grant = np.floor(grant_standard)
        grant = min_(
            where(has_earned_income, rounded_grant, grant_standard),
            float(p.maximum_grant),
        )
        return where(grant >= float(p.minimum_payment), grant, 0.0)
