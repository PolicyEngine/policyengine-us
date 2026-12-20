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
        in_care = (
            person("is_child", year) | person("hi_ccap_eligible_child", period)
        ) & (
            (person("childcare_hours_per_week", year) > 0)
            | (person("hi_ccap_monthly_care_hours", period) > 0)
        )
        # Allocate the unit bill across children in care before applying eligibility.
        person_bill = person("pre_subsidy_childcare_expenses", year)
        bill_weight = where(in_care, max_(person_bill, 0), 0)
        # Split evenly among children in care when none has a positive bill.
        has_positive_weights = spm_unit.project(spm_unit.sum(bill_weight) > 0)
        bill_weight = where(has_positive_weights, bill_weight, in_care)
        total_weight = spm_unit.project(spm_unit.sum(bill_weight))
        child_share = bill_weight / where(total_weight > 0, total_weight, 1)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        child_charge = child_share * spm_unit.project(max_(unit_bill, 0))

        # HAR 17-798.2-13(b)(2) and 17-798.3-16(a)(4): compare each eligible
        # child's provider charge against the child's maximum monthly rate.
        rate = person("hi_ccap_maximum_monthly_rate", period)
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
