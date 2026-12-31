import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_authorization_date import (
    months_since_decision,
)


class ma_ccfa_lottery_income(Variable):
    value_type = float
    entity = Person
    label = "Monthly Massachusetts CCFA lottery income at authorization"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=13",
        # PDF pages 42-43
        "https://www.mass.gov/doc/eec-2021-procedures-manual-9-2021/download#page=42",
        # PDF pages 61, 67
        "https://www.mass.gov/doc/ma-eec-ccdf-state-plan-fy-2022-2024-amend-4/download#page=61",
        "https://www.mass.gov/doc/financial-assistance-policy-slide-deck/download#page=41",
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=21",
    )

    def formula(person, period, parameters):
        authorization_dates = person.spm_unit("ma_ccfa_authorization_date", period)
        has_authorization = (authorization_dates > np.datetime64(date.min)) & (
            authorization_dates <= np.datetime64(period.stop.date)
        )
        income = person.empty_array()
        for authorization_date in np.unique(authorization_dates[has_authorization]):
            p = parameters(str(authorization_date)).gov.states.ma.eec.ccfa.income
            days = p.countable_income.lottery_lump_sum_lookback_days
            if days:
                first_day = authorization_date - np.timedelta64(days, "D")
                window = f"day:{first_day}:{days}"
                lump_sums = person("ma_ccfa_lottery_lump_sum", window, options=[ADD])
                installments = person("ma_ccfa_lottery_monthly_installments", period)
                # Only the lump sum is spread over the assessment year.
                elapsed = months_since_decision(authorization_date, period)
                share = max_(lump_sums, 0) / MONTHS_IN_YEAR
                monthly_amount = max_(installments, 0)
                if elapsed < MONTHS_IN_YEAR:
                    monthly_amount = monthly_amount + share
                income = where(
                    authorization_dates == authorization_date, monthly_amount, income
                )
        return income
