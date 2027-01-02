from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    family_total,
    unsettled_adult,
)


class ky_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=5",
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=5",
    )

    # Preserve the earlier model for months before June 2019.
    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ccap.eligibility
        person = spm_unit.members
        is_caretaker = person("is_tax_unit_head_or_spouse", period.this_year)
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        num_caretakers = spm_unit.sum(is_caretaker)
        caretaker_hours = hours * is_caretaker
        total_hours = spm_unit.sum(caretaker_hours)

        single_parent_eligible = total_hours >= p.single_parent_activity_hours
        min_caretaker_hours = spm_unit.min(where(is_caretaker, hours, np.inf))
        couple_eligible = (total_hours >= p.couple_activity_hours) & (
            min_caretaker_hours >= p.min_secondary_worker_hours
        )
        work_eligible = where(
            num_caretakers >= 2, couple_eligible, single_parent_eligible
        )
        is_tanf = spm_unit("is_tanf_enrolled", period)
        is_protection_permanency = spm_unit.any(
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        return is_tanf | work_eligible | is_protection_permanency | fallback

    def formula_2019_05_31(spm_unit, period, parameters):
        # 922 KAR 2:160 Section 4(1): a single parent must work an average of at
        # least 20 hours per week; a couple must work an average of at least 40
        # combined hours per week with the lesser-working adult averaging at least
        # 5 hours. Section 6: families enrolled in Kentucky Works (K-TAP) are
        # categorically eligible, which also breaks the CCAP <-> TANF cycle.
        # Section 5: a child receiving child protective or preventive services
        # (Protection and Permanency) is eligible without a work pathway; P&P
        # status covers a child in foster care or one receiving or needing
        # child protective or preventive services. The bypass applies unit-wide
        # because Section 5(1)(a) keys on residing with an applicant who
        # receives or needs the services, covering all co-residing children.
        # We don't model the remaining pathways individually — the
        # incapacitated-parent branch (Section 4(1)(c)), teen-parent education
        # status (Section 4(1)(e)), relative-caregiver status (Section 4(1)(d)),
        # the SNAP E&T pathway (Section 6), the education/job-training pathway
        # (Section 7), and the transitional job-search, homeless, and
        # medical-leave pathways (Section 4(2)) — set the
        # meets_ccdf_activity_test input to represent them.
        p = parameters(period).gov.states.ky.dcbs.ccap.eligibility
        person = spm_unit.members
        is_caretaker = person("ky_ccap_is_caretaker", period)
        hours = person("weekly_hours_worked_before_lsr", period.this_year)

        def works_enough(adults):
            total_hours = family_total(spm_unit, period, hours * adults)
            # Single-parent path: the sole caretaker meets the weekly-hours floor.
            single_parent_eligible = total_hours >= p.single_parent_activity_hours
            # Couple path: combined hours meet the floor and the lesser-working
            # caretaker meets the secondary-worker minimum.
            below_minimum = adults & (hours < p.min_secondary_worker_hours)
            all_meet_minimum = family_total(spm_unit, period, below_minimum) == 0
            couple_eligible = (
                total_hours >= p.couple_activity_hours
            ) & all_meet_minimum
            num_caretakers = family_total(spm_unit, period, adults)
            return where(num_caretakers >= 2, couple_eligible, single_parent_eligible)

        # Child counts alone can't tell a claimed second parent from a claimed
        # relative. If the result depends on it, the tax filers' hours decide.
        with_all = works_enough(is_caretaker)
        without = works_enough(is_caretaker & ~unsettled_adult(person, period))
        filer = person("is_tax_unit_head_or_spouse", period.this_year)
        work_eligible = where(with_all == without, with_all, works_enough(filer))
        is_tanf = spm_unit("is_tanf_enrolled", period)
        marked = person("is_in_foster_care", period) | person(
            "receives_or_needs_protective_services", period.this_year
        )
        is_protection_permanency = family_total(spm_unit, period, marked) > 0
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # The funded worker input already certifies Section 4(1) compliance.
        verified_activity = spm_unit(
            "ky_ccap_child_care_worker_exclusion_applies", period
        )
        return (
            is_tanf
            | work_eligible
            | is_protection_permanency
            | fallback
            | verified_activity
        )
