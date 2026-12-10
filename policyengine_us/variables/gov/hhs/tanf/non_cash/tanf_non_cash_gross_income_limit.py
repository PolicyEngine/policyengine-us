from policyengine_us.model_api import *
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
        "rounded monthly poverty guideline."
    )
    reference = (
        # PDF pages 28-29.
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-2.pdf#page=28",
        "https://humanservices.hawaii.gov/bessd/snap/#:~:text=SNAP%20Gross%20Monthly%20Income%20Eligibility%20Standards",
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
            # Candidate: us:snap-bbce-income-chart-rounding
            fpg = where(state == "HI", rounded_fpg, fpg)
        return gross_limit * fpg
