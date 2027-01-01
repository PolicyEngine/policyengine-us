from policyengine_us.model_api import *


class me_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine CCAP countable income"
    documentation = (
        "Above $131,072, float32 annual inputs initially advance in steps of "
        "1/64 dollar. When neighboring cents share one stored value, the "
        "lower cent is used, so only one of the two can be right. Examples "
        "are $140,000.04 and $140,000.05, and $150,650.93 and $150,650.94. "
        "For independent wards with assigned charges this total reports "
        "income of children in paid care. Each has a separate income test "
        "and fee. Unassigned bills and undivided income still pool wards. "
        "From 2020 through 2023 only the ward in care counts if just one has "
        "care hours and parent IDs account for every own child reported."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=13"

    # The exact limit and the next whole cent can share a float32 value.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        annual_total, monthly_total = income_sources(spm_unit, period, parameters)
        # Divide once per family so splitting wages cannot lower a floored fee.
        member = spm_unit.members("me_ccap_family_member", period)
        paid = spm_unit.members("me_ccap_ward_charge", period) > 0
        member = where(spm_unit.project(spm_unit.any(paid)), paid, member)
        return spm_unit.sum(annual_total * member) / MONTHS_IN_YEAR + spm_unit.sum(
            monthly_total * member
        )


def income_sources(spm_unit, period, parameters):
    sources = parameters(period).gov.states.me.dhhs.ccap.income.countable_income.sources
    annual_total = np.zeros(spm_unit.members.count, dtype=np.float64)
    monthly_total = np.zeros_like(annual_total)
    for source in sources:
        # SSI is the only monthly source. All others are yearly.
        annual = source != "ssi"
        values = spm_unit.members(source, period.this_year if annual else period)
        amounts = values.astype(np.float64)
        if values.dtype == np.float32:
            # Recover dollar-and-cent inputs before monthly conversion.
            # Keep fractional cents when no whole-cent value maps back.
            cents = np.rint(amounts * 100)
            candidate = cents / 100
            if annual:
                # Preserve exact cents. Otherwise prefer the lower matching cent.
                lower = (cents - 1) / 100
                candidate = where(
                    (lower.astype(np.float32) == values) & (candidate != amounts),
                    lower,
                    candidate,
                )
            amounts = where(candidate.astype(np.float32) == values, candidate, amounts)
        if annual:
            annual_total += amounts
        else:
            monthly_total += amounts
    return annual_total, monthly_total
