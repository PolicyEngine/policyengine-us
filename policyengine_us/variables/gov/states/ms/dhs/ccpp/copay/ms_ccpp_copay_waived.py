from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_military_retirement_income import (
    family_size,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_income import (
    monthly_income as countable_income,
)


def family_fpg(spm_unit, period, parameters, original):
    size = family_size(spm_unit, period)
    state = spm_unit.household("state_group_str", period.this_year)
    unit_size = spm_unit("spm_unit_size", period.this_year)
    # A replacement monthly guideline supplies the amount directly for
    # every size. Annual guidelines retain the table's relative sizes.
    if has_input_for_period(spm_unit.simulation, "spm_unit_fpg", period):
        return original
    if reform_changed_variable(
        spm_unit.simulation.tax_benefit_system, "spm_unit_fpg", period
    ):
        return original
    unit = fpg(unit_size, state, period.this_year, parameters)
    family = fpg(size, state, period.this_year, parameters)
    annual = spm_unit("spm_unit_fpg", period.this_year).astype(np.float64)
    adjusted = family * (annual / max_(unit, 1))
    return where(size == unit_size, original, adjusted / MONTHS_IN_YEAR)


class ms_ccpp_copay_waived(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi CCPP co-payment is waived"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=40"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.copay
        # Match legacy float32 comparison precision for direct inputs pre-FY 2027
        # and read spm_unit_fpg at `period` so monthly-reformed guidelines apply
        # to the current month rather than averaging across the year.
        monthly_income = max_(
            spm_unit("ms_ccpp_countable_income", period).astype(np.float32),
            np.float32(0),
        )
        fpl_monthly = (
            family_fpg(spm_unit, period, parameters, spm_unit("spm_unit_fpg", period))
            * p.fpg_exempt_rate
        )
        at_or_below_fpl = monthly_income <= fpl_monthly
        homeless_no_income = spm_unit.household("is_homeless", period.this_year) & (
            monthly_income == 0
        )
        return (
            at_or_below_fpl | spm_unit("is_tanf_enrolled", period) | homeless_no_income
        )

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.copay
        monthly_income = max_(countable_income(spm_unit, period), 0)
        cents_per_monthly_dollar = MONTHS_IN_YEAR * 100
        income_cents = np.rint(
            monthly_income.astype(np.float64) * cents_per_monthly_dollar
        )
        fpg_var = spm_unit.simulation.tax_benefit_system.variables["spm_unit_fpg"]
        if fpg_var.definition_period == YEAR:
            original = (
                spm_unit("spm_unit_fpg", period.this_year).astype(np.float64)
                / MONTHS_IN_YEAR
            )
        else:
            original = spm_unit("spm_unit_fpg", period).astype(np.float64)
        guideline = family_fpg(spm_unit, period, parameters, original)
        fpl_cents = np.rint(guideline * p.fpg_exempt_rate * cents_per_monthly_dollar)
        at_or_below_fpl = income_cents <= fpl_cents
        homeless_no_income = spm_unit.household("is_homeless", period.this_year) & (
            monthly_income == 0
        )
        return (
            at_or_below_fpl | spm_unit("is_tanf_enrolled", period) | homeless_no_income
        )
