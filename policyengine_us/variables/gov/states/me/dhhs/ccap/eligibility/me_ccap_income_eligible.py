from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.income.me_ccap_smi import (
    monthly_smi_for_family,
)


def _income_limit_inputs(spm_unit, period, parameters):
    p = parameters(period).gov.states.me.dhhs.ccap.income
    countable_income = spm_unit("me_ccap_countable_income", period)
    monthly_smi = spm_unit("me_ccap_smi", period)
    return countable_income, monthly_smi, p.smi_limit


class me_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Maine CCAP"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12",
        "https://legislature.maine.gov/doc/11515#page=126",
    )

    def formula_2024_01_01(spm_unit, period, parameters):
        # Maine used the federal CCDF ceiling until the July expansion.
        rate = parameters(period).gov.hhs.ccdf.income_limit_smi
        return spm_unit("me_ccap_countable_income", period) <= (
            spm_unit("me_ccap_smi", period) * rate
        )

    def formula(spm_unit, period, parameters):
        countable_income, monthly_smi, rate = _income_limit_inputs(
            spm_unit, period, parameters
        )
        return countable_income <= monthly_smi * rate

    def formula_2024_07_01(spm_unit, period, parameters):
        countable_income, monthly_smi, rate = _income_limit_inputs(
            spm_unit, period, parameters
        )
        # Annual income converted to monthly can land one float32 step above
        # the limit computed from the stored monthly SMI, even at equality.
        adjacent_limit = np.nextafter(monthly_smi * rate, np.inf)

        # Use the full-precision SMI for the cent cutoff, and honor overrides.
        calculated_smi = monthly_smi_for_family(spm_unit, period, parameters)
        precise_smi = where(
            monthly_smi == calculated_smi.astype(monthly_smi.dtype),
            calculated_smi,
            monthly_smi,
        )
        # Remove float64 noise before flooring, keeping fractional cents.
        limit_in_cents = np.round(precise_smi * rate * 100, 8)
        first_cent_above = (np.floor(limit_in_cents) + 1) / 100
        return (countable_income <= adjacent_limit) & (
            countable_income < first_cent_above.astype(countable_income.dtype)
        )
