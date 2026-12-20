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
        "schedule effective October 2026, and California's published MCE "
        "tables from October 2015, apply the state's percentage to the "
        "rounded monthly poverty guideline."
    )
    reference = (
        # PDF pages 28-29.
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-2.pdf#page=28",
        "https://humanservices.hawaii.gov/bessd/snap/#:~:text=SNAP%20Gross%20Monthly%20Income%20Eligibility%20Standards",
        "https://www.cdss.ca.gov/lettersnotices/EntRes/getinfo/acin/2015/I-75_15.pdf",
        "https://www.cdss.ca.gov/portals/9/acin/2018/i-54_18.pdf",
        "https://www.cdss.ca.gov/Portals/9/ACIN/2019/I_54_19_ES.pdf",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2020/I-65_20.pdf",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2021/I-78_21.pdf",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2024/I-45_24.pdf",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2025/I-46_25.pdf",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2026/I-40_26.pdf",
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
        # Some states publish the gross standard as their percentage of the
        # rounded 100% monthly guideline, including the per-person increment
        # above eight members. Multiplying the unrounded guideline misses
        # that table by about a dollar at the sizes that do not divide evenly.
        if limits.hi.round_gross_fpg or limits.ca.round_gross_fpg:
            rounded_fpg = snap_monthly_income_standard(
                spm_unit, period, parameters, 1.0
            )
            if limits.hi.round_gross_fpg:
                fpg = where(state == "HI", rounded_fpg, fpg)
            if limits.ca.round_gross_fpg:
                fpg = where(state == "CA", rounded_fpg, fpg)
        return gross_limit * fpg
