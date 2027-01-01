from policyengine_us.model_api import *


class va_eap_cooling_balance(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    default_value = -1
    label = "Unpaid electric balance during Virginia EAP cooling applications"
    documentation = (
        "Bill presented while otherwise eligible from June 15 through August 15 "
        "(Manual A.9, J.4, J.6 and J.7.g). Zero means paid with no further bill "
        "due in the window. A negative or missing balance leaves the annual "
        "electric expense as an estimate."
    )
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=123",
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=128",
    )


def va_eap_cooling_bill(spm_unit, period):
    expense = spm_unit("pre_subsidy_electricity_expense", period)
    # The first documented electric payment maximum covers summer 2023.
    if period.start.year < 2023:
        return expense, spm_unit.filled_array(False)
    balance = spm_unit("va_eap_cooling_balance", period)
    reported = balance >= 0
    amount = np.round(where(reported, balance, expense).astype(np.float64), 2)
    return amount, reported & (amount > 0)
