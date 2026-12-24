from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ky_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/922/002/160/12441/",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/12357/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=7",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=7",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/dcc11319.pdf#page=2",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/Volume%208%20Child%20Care%20Assistance%20Program.pdf#page=33",
    )

    def formula(spm_unit, period, parameters):
        # 922 KAR 2:160E Section 8(1), effective July 1, 2022, applies the 85% SMI
        # limit by family size at initial application, recertification, and
        # recalculation. The November 2022 ordinary amendment kept that limit.
        # Section 8(3): a child eligible under the Protection and Permanency
        # pathway (Section 5) is eligible without regard to the family's income.
        # P&P status covers a child in foster care or one receiving or needing
        # child protective or preventive services. The waiver applies unit-wide
        # because Section 5(1)(a) keys on residing with an applicant who
        # receives or needs the services — every child co-residing with that
        # applicant qualifies, not only the flagged child.
        # The Section 4(5) working-foster-parent income exclusion is covered
        # by the P&P bypass above. The Section 9(6) six-month transition
        # after exceeding the income limit depends on an income change.
        p = parameters(period).gov.states.ky.dcbs.ccap.income
        countable_income = spm_unit("ky_ccap_countable_income", period)
        # Section 4(3), renumbered to 4(4) in 2024, excludes all household
        # income for eligibility when the verified worker pathway is funded.
        exclusion_applies = spm_unit(
            "ky_ccap_child_care_worker_exclusion_applies", period
        )
        eligibility_income = where(exclusion_applies, 0, countable_income)
        family_size = spm_unit("spm_unit_size", period.this_year)
        # The HB 7 report and DCC-113 list family sizes 2-8 through September 2026.
        # Operations Manual Vol. 8 MS 2505(1)(A) (OMTL-688) lists sizes 2-15 from
        # October 1, 2026. Add the per-additional-person amount for each member
        # over the largest listed size. A CCAP family always includes at least one
        # adult and one child, so size 2 is the floor for the lookup.
        max_table_size = int(p.smi_limit.max_table_size)
        capped_size = np.clip(family_size, 2, max_table_size).astype(int)
        base_limit = p.smi_limit.main[capped_size]
        extra_members = max_(family_size - max_table_size, 0)
        smi_limit = base_limit + extra_members * p.smi_limit.additional

        # Former Section 8(1)(a)-(b): January through June 2022 intake used
        # the 2021 poverty guidelines. Renewals already used the SMI limit.
        # Only the guideline year is lagged: the family's size and state are
        # current, so a move or a birth doesn't bring in last year's household.
        # The HB 7 report publishes monthly limits rounded to whole dollars.
        enrolled = add(spm_unit, period.this_year, ["is_enrolled_in_ccdf"]) > 0
        state_group = spm_unit.household("state_group_str", period.this_year)
        annual_fpg = fpg(
            family_size, state_group, period.this_year, parameters, year_lag=1
        )
        initial_limit = np.round(annual_fpg * p.initial_fpg_rate / MONTHS_IN_YEAR)
        income_limit = where(
            (p.initial_fpg_rate > 0) & ~enrolled, initial_limit, smi_limit
        )
        is_tanf = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        is_protection_permanency = spm_unit.any(
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        return is_tanf | is_protection_permanency | (eligibility_income <= income_limit)
