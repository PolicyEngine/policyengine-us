from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_income_eligible import (
    ward_income_test,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.me.dhhs.ccap.income.me_ccap_smi import (
    family_size,
)


class me_ccap_parent_fee(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine CCAP monthly parent fee"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=27",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=26",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=27",
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("me_ccap_countable_income", period)
        monthly_smi = spm_unit("me_ccap_smi", period)
        size = family_size(spm_unit, period)
        combined = monthly_fee(countable_income, monthly_smi, size, period, parameters)
        separate = spm_unit.any(spm_unit.members("me_ccap_ward_charge", period) > 0)
        if not separate.any():
            return combined
        fees, _ = ward_fees(spm_unit, period, parameters)
        return where(separate, spm_unit.sum(fees), combined)


def ward_fees(spm_unit, period, parameters):
    income, smi, payable = ward_income_test(spm_unit, period, parameters)
    fees = monthly_fee(income, smi, 1, period, parameters)
    return where(payable, fees, 0), payable


def monthly_fee(countable_income, monthly_smi, size, period, parameters):
    # Retain the original SMI calculation outside the printed FPG bands.
    schedule = max(period.start.date, date(2024, 1, 1))
    p = parameters(schedule).gov.states.me.dhhs.ccap.copay
    # Remove arithmetic noise at band edges and whole-dollar weekly fees.
    smi_percentage = np.round(
        where(monthly_smi > 0, countable_income / monthly_smi, 0), 10
    )
    weekly_income = countable_income * MONTHS_IN_YEAR / WEEKS_IN_YEAR

    fee_rate = p.rate.calc(smi_percentage)
    raw_weekly_fee = np.floor(np.round(weekly_income * fee_rate, 8))

    cap_rate = p.cap.calc(smi_percentage)
    capped_weekly_fee = np.floor(np.round(weekly_income * cap_rate, 8))

    weekly_fee = min_(raw_weekly_fee, capped_weekly_fee)
    smi_fee = weekly_fee * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    if not date(2019, 11, 26) <= period.start.date < date(2024, 1, 1):
        return smi_fee

    earlier = parameters(period).gov.states.me.dhhs.ccap.copay
    guideline = fpg(max_(size, 1), "CONTIGUOUS_US", period.this_year, parameters)
    percent = np.round(countable_income * MONTHS_IN_YEAR * 100 / guideline, 8)
    rate = earlier.rate.calc(percent / 100)
    # E.g. 25.1% lies between "through 25%" and "26–50%".
    covered = rate == earlier.rate.calc(np.ceil(percent) / 100)
    capped = min_(rate, earlier.cap.calc(percent / 100))
    return where(covered, countable_income * capped, smi_fee)
