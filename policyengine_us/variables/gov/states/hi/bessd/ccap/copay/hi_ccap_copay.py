from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_countable_income import (
    monthly_income,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class hi_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Hawaii CCAP family co-payment"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2024/11/ACF-118-CCDF-FFY-2025-2027-For-Hawaii.pdf#page=39",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=35",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        copay_rate = spm_unit("hi_ccap_copay_rate", period)
        # From August 6, 2021, the co-payment is the sliding-fee tier
        # multiplied by the family unit's monthly gross income, assessed
        # once per family (HAR 17-798.3-14(4); the tier itself is selected
        # at step (3)). Before then, it was the tier multiplied by the
        # department's maximum rate allowable, per child in care
        # (HAR 17-798.2-14(b)(4)).
        # "Gross income" is a defined term in both chapters: "all
        # non-excluded earned and unearned income as specified in this
        # chapter" (HAR 17-798.3-2; identically HAR 17-798.2-2). The
        # counted sources are listed in 17-798.3-10(b) and the exclusions,
        # including the 17-798.3-11(8) earnings of minor children who are
        # at least half-time students, in 17-798.3-11 (mirroring
        # 17-798.2-10 and -11). The statutory monthly gross income is
        # therefore the same countable income that selects the tier.
        if p.income_based_in_effect:
            base = monthly_income(spm_unit, period, parameters)
        else:
            base = add(spm_unit, period, ["hi_ccap_maximum_monthly_rate"])
        return base * copay_rate

    def formula_2024_10_01(spm_unit, period, parameters):
        # FFY 2025–2027 CCDF plan 3.3.1. Apply family waivers before
        # provider-specific reductions, leaving the scheduled tier intact.
        year = period.this_year
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        size = spm_unit("hi_ccap_family_size", year)
        guideline = where(
            size == spm_unit("spm_unit_size", year),
            spm_unit("spm_unit_fpg", year),
            fpg(size, spm_unit.household("state_group_str", year), year, parameters),
        )
        income = monthly_income(spm_unit, period, parameters)
        limit = (guideline * p.waiver_fpg_rate / MONTHS_IN_YEAR).astype(income.dtype)
        protective_care = spm_unit.any(
            spm_unit.members("hi_ccap_court_ordered_protective_care", period)
        )
        rate = spm_unit("hi_ccap_copay_rate", period)
        homeless = spm_unit.household("is_homeless", year)
        return where((income <= limit) | protective_care | homeless, 0, income * rate)
