from policyengine_us.model_api import *


class hi_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Hawaii CCAP benefit amount"
    definition_period = MONTH
    defined_for = "hi_ccap_eligible"
    reference = (
        # PDF pages 9, 36-37, 71
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        # PDF pages 27-29
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=27",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        rate = person("hi_ccap_maximum_monthly_rate", period)
        in_care = (
            person("is_child", year) | person("hi_ccap_eligible_child", period)
        ) & (
            (person("childcare_hours_per_week", year) > 0)
            | (person("hi_ccap_monthly_care_hours", period) > 0)
            | (rate > 0)
        )
        # Allocate the unit bill across children in care, preserving reported
        # per-child expenses and splitting any remainder across omitted entries.
        # pre_subsidy_childcare_expenses defaults to -0.0 when omitted, distinct
        # from an explicit +0.0 charge.
        unit_bill = max_(spm_unit("spm_unit_pre_subsidy_childcare_expenses", period), 0)
        unit_bill_proj = spm_unit.project(unit_bill)
        has_person_input = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        )
        person_bill = person("pre_subsidy_childcare_expenses", year)
        is_reported = has_person_input & ~np.signbit(person_bill)
        reported_charge = where(
            in_care & is_reported,
            max_(person_bill, 0) / MONTHS_IN_YEAR,
            0,
        )
        omitted_in_care = in_care & ~is_reported
        sum_reported = spm_unit.project(spm_unit.sum(reported_charge))
        n_omitted = spm_unit.project(spm_unit.sum(omitted_in_care))
        n_in_care = spm_unit.project(spm_unit.sum(in_care))

        # When some children in care are omitted, keep reported charges (scaled
        # down only if reported charges exceed the unit bill) and split the
        # remaining unit bill evenly among omitted children in care.
        scaled_reported = (
            reported_charge * unit_bill_proj / where(sum_reported > 0, sum_reported, 1)
        )
        even_all = where(
            in_care, unit_bill_proj / where(n_in_care > 0, n_in_care, 1), 0
        )
        even_omitted = where(
            omitted_in_care,
            max_(unit_bill_proj - sum_reported, 0) / where(n_omitted > 0, n_omitted, 1),
            0,
        )
        partial_allocation = where(
            sum_reported <= unit_bill_proj,
            reported_charge + even_omitted,
            scaled_reported,
        )
        full_allocation = where(sum_reported > 0, scaled_reported, even_all)
        child_charge = where(n_omitted > 0, partial_allocation, full_allocation)

        # HAR 17-798.2-13(b)(2) and 17-798.3-16(a)(4): compare each eligible
        # child's provider charge against the child's maximum monthly rate.
        child_capped = min_(child_charge, max_(rate, 0))
        capped_expenses = spm_unit.sum(child_capped)

        # HAR 17-798.3-16(b): starting August 6, 2021, waive up to $100 per
        # eligible child in qualifying care (limited to the child's charge).
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        provider = person("hi_ccap_provider_category", period)
        qualifying_provider = np.isin(provider.decode_to_str(), p.waiver_providers)
        is_qualifying = (child_capped > 0) & qualifying_provider
        is_nonqualifying = (child_capped > 0) & ~qualifying_provider
        waiver = spm_unit.sum(
            where(is_qualifying, min_(child_charge, p.waiver_amount), 0)
        )
        remaining_copay = max_(spm_unit("hi_ccap_copay", period) - waiver, 0)

        # HAR 17-798.3-16(b)(3): in a mixed-provider family, do not collect any
        # remaining copay beyond the computed payments for nonqualifying children.
        has_mixed_providers = spm_unit.any(is_qualifying) & spm_unit.any(
            is_nonqualifying
        )
        nonqualifying_capped = spm_unit.sum(where(is_nonqualifying, child_capped, 0))
        collected_copay = where(
            has_mixed_providers,
            min_(remaining_copay, nonqualifying_capped),
            remaining_copay,
        )
        return max_(capped_expenses - collected_copay, 0)
