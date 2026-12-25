from policyengine_us.model_api import *


class ks_tanf_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas TANF maximum benefit amount"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 29-30. K.A.R. 30-4-100 and 30-4-101
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/KEESM/Appendix/F-5_TABLEII-TAFSharedLiving.htm",
        "https://content.dcf.ks.gov/ees/keesm/appendix/F-4_TAFtable07_11.pdf#page=1",
        "https://www.dcf.ks.gov/services/ees/Documents/Reports/TANF%20State%20Plan%20FFY%202024%20-%202026.pdf#page=29",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # Per the Kansas TANF State Plan (FFY 2024-2026) and K.A.R. 30-4-101:
        # the combined payment standard varies by assistance unit size, county
        # group, and living arrangement. The assistance unit size excludes SSI
        # recipients (KEESM 4113); the shelter portion is reduced for shared
        # living arrangements.
        p = parameters(period).gov.states.ks.dcf.tanf
        size = spm_unit("ks_tanf_monthly_assistance_unit_size", period)
        county_group = spm_unit("ks_tanf_county_group", period.this_year)
        # Table II (Appendix F-5) applies when someone outside the plan lives
        # in the home, and an excluded SSI recipient does. Table I still
        # applies when that recipient is the only one outside the plan and has
        # the one-third SSI reduction (Appendix F-4, item 2), also when the
        # household reports shared living.
        person = spm_unit.members
        excluded = ~person("ks_tanf_is_monthly_assistance_unit_member", period)
        arrangement = person("ssi_federal_living_arrangement", period)
        has_one_third_reduction = (
            arrangement == arrangement.possible_values.ANOTHER_PERSONS_HOUSEHOLD
        )
        excluded_people = spm_unit.sum(excluded)
        people_outside_unit = spm_unit.household(
            "household_size", period.this_year
        ) - spm_unit("spm_unit_size", period.this_year)
        only_one_third_reduction = (
            (excluded_people == 1)
            & (people_outside_unit == 0)
            & spm_unit.any(excluded & has_one_third_reduction)
        )
        is_shared = (
            (
                spm_unit.household("is_shared_living", period.this_year)
                | (excluded_people > 0)
            )
            & ~only_one_third_reduction
            & ~spm_unit("ks_tanf_non_shared_living_exception", period)
        )
        shared_size = min_(size, p.max_shared_family_size_in_table)
        non_shared_size = min_(size, p.max_family_size_in_table)
        ps = p.payment_standard
        base = where(
            is_shared,
            ps.shared[county_group][shared_size],
            ps.non_shared[county_group][non_shared_size],
        )
        # Each table adds the per-person amount beyond its last size.
        additional_people = size - where(is_shared, shared_size, non_shared_size)
        return base + additional_people * ps.additional_person_amount
