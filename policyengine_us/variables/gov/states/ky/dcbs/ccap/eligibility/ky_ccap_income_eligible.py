from policyengine_core.periods import instant
from policyengine_us.model_api import *


class ky_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/12357/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=7",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/dcc11319.pdf#page=2",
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
        p = parameters(period).gov.states.ky.dcbs.ccap.income.smi_limit
        countable_income = spm_unit("ky_ccap_countable_income", period)
        # Section 4(3), renumbered to 4(4) in 2024, excludes all household
        # income for eligibility when the verified worker pathway is funded.
        # Monthly determinations can use the exclusion beginning October 24.
        worker_exclusion = spm_unit(
            "ky_ccap_child_care_worker_income_exclusion", period
        )
        exclusion_applies = worker_exclusion & (period.stop >= instant("2022-10-24"))
        eligibility_income = where(exclusion_applies, 0, countable_income)
        family_size = spm_unit("spm_unit_size", period.this_year)
        # The income table lists limits for family sizes 2-8. For larger families,
        # add the per-additional-person amount for each member over eight. A
        # CCAP family always includes at least one adult and one child, so the
        # table's smallest size (2) is used as the floor for the lookup.
        capped_size = np.clip(family_size, 2, 8).astype(int)
        base_limit = p.main[capped_size]
        extra_members = max_(family_size - 8, 0)
        income_limit = base_limit + extra_members * p.additional
        is_tanf = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        is_protection_permanency = spm_unit.any(
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        return is_tanf | is_protection_permanency | (eligibility_income <= income_limit)
