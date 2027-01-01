from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.tanf_non_cash_fpg import (
    tanf_non_cash_fpg_amounts,
)
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    snap_monthly_income_standard,
)


class tanf_non_cash_gross_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    label = "TANF non-cash gross income limit"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Monthly gross income limit for the TANF non-cash benefit "
        "conferring SNAP broad-based categorical eligibility. Hawaii's "
        "schedule effective October 2026 applies its percentage to the "
        "rounded monthly poverty guideline. Ohio's, from October 2024, rounds "
        "its percentage up to the next dollar."
    )
    reference = (
        # PDF pages 28-29.
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-2.pdf#page=28",
        "https://humanservices.hawaii.gov/bessd/snap/#:~:text=SNAP%20Gross%20Monthly%20Income%20Eligibility%20Standards",
        # Ohio's table of limits.
        "https://dam.assets.ohio.gov/image/upload/jfs.ohio.gov/EBS/Programs%20Rules%20and%20Resources/Food%20Assistance/Food%20Assistance%20Change%20Letters/2024/FACT_101_-_October_1_2024_Mass_Change.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        state = spm_unit.household("state_code_str", period.this_year)
        limits = parameters(period).gov.hhs.tanf.non_cash.income_limit
        gross_limit = limits.gross[state]
        hheod = spm_unit("is_tanf_non_cash_hheod", period)
        gross_limit = where(hheod, limits.gross_hheod[state], gross_limit)

        ny = state == "NY"
        has_dependent_care = spm_unit("snap_dependent_care_deduction", period) > 0
        has_earned_income = spm_unit("snap_earned_income", period) > 0
        ny_gross_limit = where(
            has_dependent_care | hheod,
            limits.ny.dependent_care,
            where(
                has_earned_income,
                limits.ny.earned_income,
                limits.gross.NY,
            ),
        )
        gross_limit = where(ny, ny_gross_limit, gross_limit)

        fpg = spm_unit("tanf_non_cash_fpg", period)
        if limits.hi.round_gross_fpg:
            # Hawaii publishes 200% of its rounded 100% monthly standard,
            # including the per-person increment above eight members.
            rounded_fpg = snap_monthly_income_standard(
                spm_unit, period, parameters, 1.0
            )
            fpg = where(state == "HI", rounded_fpg, fpg)
        limit = gross_limit * fpg
        rounds_up = np.isin(state, limits.gross_limit_rounded_up_states)
        if not np.any(rounds_up):
            return limit
        # These states round like the federal standards (7 CFR 273.9(a)(3)(i)): up to
        # eight people in one step, then a rounded amount for each more. Another
        # state's rate can be infinite, so it's left out of the arithmetic.
        rate = where(rounds_up, gross_limit, 0)
        size = spm_unit("tanf_non_cash_unit_size", period)
        p_snap = parameters(period).gov.usda.snap.income.limit
        additional_people = max_(size - p_snap.increment_household_size_threshold, 0)
        _, additional_fpg = tanf_non_cash_fpg_amounts(spm_unit, period, parameters)
        increment = additional_fpg / MONTHS_IN_YEAR
        rounded_limit = np.ceil(
            np.round(rate * (fpg - additional_people * increment), 2)
        ) + additional_people * np.ceil(np.round(rate * increment, 2))
        return where(rounds_up, rounded_limit, limit)
