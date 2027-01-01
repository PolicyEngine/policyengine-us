from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class in_ccdf(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF benefit amount"
    documentation = (
        "Enter each child's own pre_subsidy_childcare_expenses to compare it with "
        "that child's ceiling, and 0 for free care. The rest of the family's bill "
        "is split among the children without an entry by what their vouchers can "
        "pay. Enter every child's own charge if one of them has a part-time "
        "voucher; without it the model estimates the split, and the benefit can "
        "be too high."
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
        voucher_share = where(
            person("in_ccdf_has_part_time_voucher", period),
            p.rates.part_time_voucher_share,
            1,
        )
        child_charge, itemizes = child_charges(spm_unit, year, rate, voucher_share)
        # Without charges per child, no charge limits a single voucher.
        person_itemizes = spm_unit.project(itemizes)
        charge = where(person_itemizes, child_charge / MONTHS_IN_YEAR, np.inf)
        covered = min_(charge, rate)
        minimum = p.copay.minimum_weekly_subsidy * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # The copay comes off the youngest child's voucher first, then the next
        # youngest's. A part-time voucher pays half of the full-time subsidy,
        # the rate less the copay. The family pays any charge above the rate.
        youngest_first = person.get_rank(
            spm_unit, each_age_in_month(person, period), condition=covered > 0
        )
        copay_left = monthly_copay
        subsidy = 0
        for rank in range(int(youngest_first.max()) + 1):
            is_ranked = youngest_first == rank
            left = spm_unit.project(copay_left)
            # A copay above a child's covered care leaves the voucher a minimum,
            # and the next child's voucher bears that much more of the copay.
            exceeds = np.round(left - covered, 2) > 0
            kept = where(exceeds & person_itemizes, min_(minimum, covered), 0)
            child_copay = min_(left, covered - kept) * is_ranked
            child_subsidy = where(
                kept > 0,
                kept * voucher_share,
                min_(charge - child_copay, (rate - child_copay) * voucher_share),
            )
            subsidy += spm_unit.sum(where(is_ranked, child_subsidy, 0))
            copay_left = copay_left - spm_unit.sum(child_copay)
        # No child's charge is known: compare the family's bill with the pooled
        # ceilings, and keep one minimum for the family.
        pooled_rate = spm_unit.sum(rate)
        capped_bill = min_(family_bill, pooled_rate)
        largest_share = spm_unit.max(where(rate > 0, voucher_share, 0))
        pooled_subsidy = where(
            (capped_bill > 0) & (monthly_copay > capped_bill),
            min_(minimum, capped_bill) * largest_share,
            max_(min_(family_bill - monthly_copay, subsidy), 0),
        )
        return where(itemizes, subsidy, pooled_subsidy)


def child_charges(spm_unit, year, rate, voucher_share):
    """Each child's charge, and whether the family's entries tell them apart.

    A parent's entry is the family's bill and says nothing about one child's
    charge. What the children's charges leave open of the family's bill is for
    the children without an entry, in proportion to what their vouchers can pay:
    the ceiling, or half of it if the voucher is part-time. If every covered
    child is entered as free care, a family bill contradicts that, and the
    entries say nothing about it.
    """
    person = spm_unit.members
    charge = person("pre_subsidy_childcare_expenses", year)
    # A household that enters is_child for one person leaves the others False.
    is_child = (person("age", year) < 18) | (rate > 0)
    entered = reports_childcare_charge(person, year) & is_child
    known = entered & (rate > 0)
    left_blank = ~entered & (rate > 0)
    itemizes = spm_unit.any(known & (charge > 0)) | (
        spm_unit.any(known) & spm_unit.any(left_blank)
    )
    family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    open_bill = family_bill - spm_unit.sum(charge * entered)
    open_bill = where(np.round(open_bill) > 0, open_bill, 0)
    voucher = rate * voucher_share * ~entered
    vouchers = spm_unit.sum(voucher)
    # The open part of the bill as a multiple of those children's vouchers.
    bill_to_vouchers = open_bill / where(vouchers > 0, vouchers, 1)
    share = voucher * spm_unit.project(bill_to_vouchers)
    return where(entered, charge, share), itemizes
