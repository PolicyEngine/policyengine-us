from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap._exhibits_before_2020 import (
    months_of_care,
)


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
        child = person("is_child", year) | person("hi_ccap_eligible_child", period)
        in_care = child & (
            (person("childcare_hours_per_week", year) > 0)
            | (person("hi_ccap_monthly_care_hours", period) > 0)
            | (rate > 0)
        )
        bill_months = MONTHS_IN_YEAR
        exhibits = parameters(period).gov.states.hi.bessd.ccap.exhibits_before_2020
        if exhibits.in_effect:
            has_care, bill_months = months_of_care(person, year)
            in_care = in_care | (child & has_care)
        # Allocate the unit bill across children in care in exact integer
        # annual cents before dividing by 12 so float32 monthly residuals do
        # not assign phantom charges to omitted siblings.
        # pre_subsidy_childcare_expenses defaults to -0.0 when omitted,
        # distinct from an explicit +0.0 charge.
        unit_bill_raw = max_(
            spm_unit("spm_unit_pre_subsidy_childcare_expenses", year), 0
        )
        unit_bill_raw_proj = spm_unit.project(unit_bill_raw)
        unit_bill_annual_cents = np.rint(unit_bill_raw.astype(np.float64) * 100)
        unit_bill_proj_cents = spm_unit.project(unit_bill_annual_cents)
        has_person_input = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        )
        person_bill = person("pre_subsidy_childcare_expenses", year)
        is_reported = has_person_input & ~np.signbit(person_bill)
        reported_annual_cents = where(
            in_care & is_reported,
            np.rint(max_(person_bill.astype(np.float64), 0.0) * 100),
            0.0,
        )
        omitted_in_care = in_care & ~is_reported
        sum_reported_cents = spm_unit.project(spm_unit.sum(reported_annual_cents))
        n_omitted = spm_unit.project(spm_unit.sum(omitted_in_care))
        n_in_care = spm_unit.project(spm_unit.sum(in_care))

        # When the summed itemized annual charges round to the exact same
        # float32 value as the stored unit bill, the unit bill is fully
        # accounted for with zero remainder (preventing phantom cents from
        # float32 quantization on large annual bills while preserving
        # distinguishable one-cent remainders).
        fully_accounted = (sum_reported_cents / 100.0).astype(
            unit_bill_raw.dtype
        ) == unit_bill_raw_proj
        remainder_annual_cents = where(
            fully_accounted,
            0.0,
            max_(unit_bill_proj_cents - sum_reported_cents, 0.0),
        )

        # When some children in care are omitted, keep reported charges (scaled
        # down only if reported charges exceed the unit bill) and split the
        # remaining unit bill evenly among omitted children in care.
        scaled_reported_cents = (
            reported_annual_cents
            * unit_bill_proj_cents
            / where(sum_reported_cents > 0, sum_reported_cents, 1.0)
        )
        even_all_cents = where(
            in_care,
            unit_bill_proj_cents / where(n_in_care > 0, n_in_care, 1.0),
            0.0,
        )
        even_omitted_cents = where(
            omitted_in_care,
            remainder_annual_cents / where(n_omitted > 0, n_omitted, 1.0),
            0.0,
        )
        partial_allocation_cents = where(
            fully_accounted | (sum_reported_cents <= unit_bill_proj_cents),
            reported_annual_cents + even_omitted_cents,
            scaled_reported_cents,
        )
        full_allocation_cents = where(
            sum_reported_cents > 0, scaled_reported_cents, even_all_cents
        )
        child_charge = where(
            n_omitted > 0, partial_allocation_cents, full_allocation_cents
        ) / (bill_months * 100)

        # HAR 17-798.2-13(b)(2) and 17-798.3-16(a)(4): compare each eligible
        # child's provider charge against the child's maximum monthly rate.
        child_capped = min_(child_charge, max_(rate.astype(np.float64), 0.0))
        capped_expenses = spm_unit.sum(child_capped)

        # HAR 17-798.3-16(b): starting August 6, 2021, waive up to $100 per
        # eligible child in qualifying care (limited to the child's charge).
        p = parameters(period).gov.states.hi.bessd.ccap.copay
        provider = person("hi_ccap_provider_category", period)
        qualifying_provider = np.isin(provider.decode_to_str(), p.waiver_providers)
        is_qualifying = (child_capped > 0) & qualifying_provider
        is_nonqualifying = (child_capped > 0) & ~qualifying_provider
        waiver = spm_unit.sum(
            where(is_qualifying, min_(child_charge, float(p.waiver_amount)), 0.0)
        )
        copay = spm_unit("hi_ccap_copay", period).astype(np.float64)
        if exhibits.in_effect:
            # Hawaii CCDF Plan FFY 2019–2021, p. 154, applies the share
            # to each child's payment after limiting it to the actual bill.
            share = spm_unit("hi_ccap_copay_rate", period)
            copay = min_(copay, share * capped_expenses)
        remaining_copay = max_(copay - waiver, 0.0)

        # HAR 17-798.3-16(b)(3): in a mixed-provider family, do not collect any
        # remaining copay beyond the computed payments for nonqualifying children.
        has_mixed_providers = spm_unit.any(is_qualifying) & spm_unit.any(
            is_nonqualifying
        )
        nonqualifying_capped = spm_unit.sum(where(is_nonqualifying, child_capped, 0.0))
        collected_copay = where(
            has_mixed_providers,
            min_(remaining_copay, nonqualifying_capped),
            remaining_copay,
        )
        return max_(capped_expenses - collected_copay, 0.0)
