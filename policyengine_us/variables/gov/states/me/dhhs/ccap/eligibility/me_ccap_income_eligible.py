from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.income.me_ccap_countable_income import (
    income_sources,
)


def ward_income_test(spm_unit, period, parameters):
    charge = spm_unit.members("me_ccap_ward_charge", period)
    annual, monthly = income_sources(spm_unit, period, parameters)
    income = annual / MONTHS_IN_YEAR + monthly
    smi = spm_unit.project(spm_unit("me_ccap_smi", period))
    rate = parameters(period).gov.states.me.dhhs.ccap.income.smi_limit
    payable = (charge > 0) & _within_income_limit(income, smi * rate)
    return income, smi, payable


def _within_income_limit(income, limit):
    # Allow only floating-point noise from size adjustment and division by 12.
    return (income <= limit) | np.isclose(income, limit, rtol=1e-15, atol=0)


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

    def formula(spm_unit, period, parameters):
        rate = parameters(period).gov.states.me.dhhs.ccap.income.smi_limit
        income = spm_unit("me_ccap_countable_income", period)
        combined = _within_income_limit(income, spm_unit("me_ccap_smi", period) * rate)
        separate = spm_unit.any(spm_unit.members("me_ccap_ward_charge", period) > 0)
        if not separate.any():
            return combined
        _, _, payable = ward_income_test(spm_unit, period, parameters)
        return where(separate, spm_unit.any(payable), combined)
