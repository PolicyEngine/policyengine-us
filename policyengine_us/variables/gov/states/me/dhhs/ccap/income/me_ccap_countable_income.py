from policyengine_us.model_api import *


class me_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine CCAP countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=13"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # The exact limit and the next whole cent can share a float32 value.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        sources = parameters(
            period
        ).gov.states.me.dhhs.ccap.income.countable_income.sources
        annual_total = np.zeros(spm_unit.members.count, dtype=np.float64)
        monthly_total = np.zeros_like(annual_total)
        for source in sources:
            annual = (
                spm_unit.members.entity.get_variable(source).definition_period == YEAR
            )
            values = spm_unit.members(source, period.this_year if annual else period)
            amounts = values.astype(np.float64)
            if values.dtype == np.float32:
                # Recover dollar-and-cent inputs before monthly conversion.
                # Keep fractional cents when no whole-cent value maps back.
                cents = np.rint(amounts * 100)
                candidate = cents / 100
                if annual:
                    # Preserve exact cents. Otherwise prefer the lower matching cent.
                    lower = (cents - 1) / 100
                    candidate = where(
                        (lower.astype(np.float32) == values) & (candidate != amounts),
                        lower,
                        candidate,
                    )
                amounts = where(
                    candidate.astype(np.float32) == values, candidate, amounts
                )
            if annual:
                annual_total += amounts
            else:
                monthly_total += amounts
        # Divide once per family so splitting wages cannot lower a floored fee.
        return spm_unit.sum(annual_total) / MONTHS_IN_YEAR + spm_unit.sum(monthly_total)
