from policyengine_us.model_api import *


def months_since_decision(dates, period):
    """Zero in the month containing the decision, including mid-month dates."""
    month = np.datetime64(period.start.date, "M")
    return (month - dates.astype("datetime64[M]")).astype(int)


def confirmed_months(spm_unit, period):
    """Months since a continuously documented decision, zero for a fresh test.

    Apply the consolidated policies to the 2026 and later authorization
    cohorts. Enrollment alone doesn't distinguish a renewal from continuation.
    """
    dates = spm_unit("ma_ccfa_authorization_date", period)
    elapsed = months_since_decision(dates, period)
    active = (
        (dates >= np.datetime64("2026-01-01"))
        & (elapsed > 0)
        & (elapsed < MONTHS_IN_YEAR)
    )
    active &= spm_unit("ma_ccfa_enrolled", period)
    for offset in range(1, MONTHS_IN_YEAR):
        check = active & (elapsed >= offset)
        if not np.any(check):
            break
        previous = period.offset(-offset, MONTH)
        same = spm_unit("ma_ccfa_authorization_date", previous) == dates
        active &= ~check | (same & spm_unit("ma_ccfa_enrolled", previous))
    return where(active, elapsed, 0)


class ma_ccfa_authorization_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Massachusetts CCFA authorization or reauthorization date"
    definition_period = MONTH
    default_value = date.min
    documentation = (
        "Date of the authorization or reauthorization used to assess lottery "
        "income for the month. A lump sum counts for twelve months including "
        "the decision month. For continued activity and fee protection, enter "
        "enrollment and repeat the same decision date each month from the "
        "authorization through month twelve. Enter the new date at renewal. "
        "Use the provisional authorization date when "
        "carrying its lottery assessment into the full authorization."
    )
    reference = (
        "https://www.mass.gov/doc/eec-2021-procedures-manual-9-2021/download#page=42",
        # PDF pages 34-35, 44
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=34",
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download",
    )

    def formula(spm_unit, period, parameters):
        return date.min
