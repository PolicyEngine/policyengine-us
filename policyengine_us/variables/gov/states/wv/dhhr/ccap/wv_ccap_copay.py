from policyengine_us.model_api import *


class wv_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "West Virginia CCAP family co-payment"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = (
        "https://bfa.wv.gov/media/6826/download?inline#page=1",
        "https://bfa.wv.gov/media/6766/download?inline#page=65",
        "https://bfa.wv.gov/media/39915/download?inline#page=39",
    )

    def formula(spm_unit, period, parameters):
        # Appendix A: daily co-payment per child looked up by family size and
        # FPL ratio. Manual §6.4.3.2: fees are daily, assessed for each child
        # in care. Manual §6.4.3.4: capped at three youngest children.
        p = parameters(period).gov.states.wv.dhhr.ccap.copayment
        countable_income = spm_unit("wv_ccap_countable_income", period)
        fpg = spm_unit("wv_ccap_fpg", period)
        family_size = spm_unit("wv_ccap_family_size", period)
        # Look up daily fee per child from Appendix A by family size column.
        # Families with twelve or more people use the eleven-person column.
        rate = p.rate
        # Appendix A includes each row's printed whole-dollar top. The
        # thresholds encode the next row with a 0.0001 offset.
        daily_fee_per_child = np.zeros_like(countable_income)
        column = min_(family_size, 11)
        for size in range(1, 12):
            scale = getattr(rate, f"size_{size}")
            for threshold, amount in zip(scale.thresholds[1:], scale.amounts[1:]):
                row_top = np.floor(np.round(fpg * round(threshold, 2), 2) + 0.5)
                daily_fee_per_child = where(
                    (column == size) & (countable_income > row_top),
                    amount,
                    daily_fee_per_child,
                )
        person = spm_unit.members
        is_eligible_child = person("wv_ccap_eligible_child", period)
        monthly_care_days = person(
            "childcare_attending_days_per_month", period.this_year
        )
        member = person("wv_ccap_family_member", period)
        in_care = is_eligible_child & (monthly_care_days > 0) & member
        num_in_care = spm_unit.sum(in_care)
        total_monthly_days = spm_unit.sum(monthly_care_days * in_care)
        # Per Manual §6.4.3.4: fee waived for any child beyond the three
        # youngest. We don't track child ordering, so apply the cap as a
        # uniform 3/N scaling across all eligible children in care.
        billed_share = where(
            num_in_care > 0,
            min_(num_in_care, p.max_billed_children) / max_(num_in_care, 1),
            0,
        )
        uncapped_copay = daily_fee_per_child * total_monthly_days * billed_share
        # CCDF State Plan §3.1.1 caps the family fee at 7% of gross income.
        capped_copay = min_(uncapped_copay, max_(countable_income, 0) * p.max_share)
        # Manual §6.4.1 / CCDF Plan §3.3.1: foster-care children pay no fee.
        # Only a foster child in this CCAP family waives its fee.
        # We don't track kinship-care placements (CCDF Plan §3.3.1(vi)),
        # CPS Safety/Treatment Plans (Manual §6.4.1), or protective-services
        # status (CCDF Plan §3.3.1(vi)) at the moment, so the corresponding
        # fee waivers are not applied.
        has_foster_child = spm_unit.any(person("is_in_foster_care", period) & member)
        return where(has_foster_child, 0, capped_copay)
