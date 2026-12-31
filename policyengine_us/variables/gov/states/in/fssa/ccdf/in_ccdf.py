from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)


class in_ccdf(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF benefit amount"
    documentation = (
        "Enter each child's own pre_subsidy_childcare_expenses to compare it with "
        "that child's ceiling, and 0 for free care. When only the family's bill "
        "is entered, it is compared with the sum of the children's ceilings."
    )
    definition_period = MONTH
    defined_for = "in_ccdf_eligible"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=36",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states["in"].fssa.ccdf
        rate = person("in_ccdf_max_rate_per_child", period)
        monthly_copay = spm_unit("in_ccdf_copay", period)
        family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        itemizes = itemizes_childcare_charges(spm_unit, year)
        # Without charges per child, no charge limits a single voucher.
        charge = where(
            spm_unit.project(itemizes),
            person("pre_subsidy_childcare_expenses", period),
            np.inf,
        )
        covered = min_(charge, rate)
        voucher_share = where(
            person("in_ccdf_has_part_time_voucher", period),
            p.rates.part_time_voucher_share,
            1,
        )
        minimum = p.copay.minimum_weekly_subsidy * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # The copay comes off the youngest child's voucher first, then the next
        # youngest's. A part-time voucher pays half of the full-time subsidy,
        # the rate less the copay. The family pays any charge above the rate.
        youngest_first = person.get_rank(
            spm_unit, person("age_in_month", period), condition=covered > 0
        )
        copay_left = monthly_copay
        subsidy = 0
        minimums = 0
        for rank in range(int(youngest_first.max()) + 1):
            is_ranked = youngest_first == rank
            child_copay = min_(spm_unit.project(copay_left), covered) * is_ranked
            child_subsidy = min_(
                charge - child_copay, (rate - child_copay) * voucher_share
            )
            subsidy += spm_unit.sum(where(is_ranked, child_subsidy, 0))
            # A copay above a child's covered care leaves the voucher a minimum.
            child_covered = spm_unit.sum(where(is_ranked, covered, 0))
            exceeds = np.round(copay_left - child_covered, 2) > 0
            child_share = spm_unit.sum(where(is_ranked, voucher_share, 0))
            minimums += exceeds * min_(minimum, child_covered) * child_share
            copay_left = max_(copay_left - child_covered, 0)
        # Only the family's bill is known: compare it with the pooled ceilings,
        # and keep one minimum for the family.
        pooled_rate = spm_unit.sum(rate)
        capped_bill = min_(family_bill, pooled_rate)
        largest_share = spm_unit.max(where(rate > 0, voucher_share, 0))
        pooled_subsidy = where(
            (capped_bill > 0) & (monthly_copay > capped_bill),
            min_(minimum, capped_bill) * largest_share,
            max_(min_(family_bill - monthly_copay, subsidy), 0),
        )
        return where(itemizes, subsidy + minimums, pooled_subsidy)
