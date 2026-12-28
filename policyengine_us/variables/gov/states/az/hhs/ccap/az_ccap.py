from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.copay.az_ccap_copay import (
    child_copay,
)
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_eligible import (
    assisted_children,
)


class az_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program benefit"
    definition_period = MONTH
    defined_for = "az_ccap_eligible"
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-1227A.pdf",
        # R6-5-4925 and Appendix B, PDF pages 41 and 44.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=41",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        assisted_child = person("az_ccap_assisted_child", period)
        reimbursement = person("az_ccap_max_reimbursement", period)
        max_reimbursement = spm_unit.sum(where(assisted_child, reimbursement, 0))
        year = period.this_year
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        days = person("childcare_attending_days_per_month", year)
        shares = person("shares_childcare_bill", year)
        unpriced = shares & (days > 0)
        invoices = 0
        remainder = bill
        has_invoices = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        )
        if has_invoices:
            invoices = person("pre_subsidy_childcare_expenses", year)
            # Omitted invoices default to -0.0. An explicit zero means free care.
            omitted = (invoices == 0) & np.signbit(invoices)
            unpriced = unpriced & omitted
            # A parent may repeat the household total. Keep an older
            # attendee's own charge even when only minors share the bill.
            invoices = where(shares | (days > 0), max_(invoices, 0), 0)
            remainder = max_(bill - spm_unit.sum(invoices), 0)
        covered = assisted_child & (reimbursement > 0)
        authorized = spm_unit.sum(where(covered, invoices, 0))
        authorized = where(bill > 0, min_(authorized, bill), authorized)
        # Attendance identifies children in care, but cannot tell us who paid.
        has_covered = spm_unit.any(unpriced & covered)
        has_uncovered = spm_unit.any(unpriced & ~covered)
        authorized += where(has_covered & ~has_uncovered, remainder, 0)
        copay = spm_unit("az_ccap_copay", period)
        benefit = min_(authorized / MONTHS_IN_YEAR, max_reimbursement) - copay

        # Appendix B limits each provider to its charge and the child's
        # net ceiling. Only apply this additional cap to complete invoices.
        if has_invoices:
            net = max_(reimbursement - child_copay(spm_unit, period, parameters), 0)
            individual = min_(invoices / MONTHS_IN_YEAR, net)
            total = spm_unit.sum(where(covered, individual, 0))
            benefit = where(spm_unit.any(unpriced), benefit, min_(benefit, total))

        # For an ambiguous balance, keep the pre-limit payment up to the
        # assisted children's net ceiling. Both limits apply after copays.
        ambiguous = (remainder > 0) & has_covered & has_uncovered
        if not np.any(ambiguous):
            return max_(benefit, 0)
        eligible = assisted_children(spm_unit, period)
        all_maximum = spm_unit.sum(where(eligible, reimbursement, 0))
        chargeable = eligible & ~person("is_in_foster_care", period)
        daily = parameters(period).gov.states.az.hhs.ccap.copay.daily
        fee = daily[spm_unit("az_ccap_fee_level", period)]
        all_copay = where(
            spm_unit("az_ccap_copay_exempt", period),
            0,
            fee * spm_unit.sum(where(chargeable, days, 0)),
        )
        previous = min_(bill / MONTHS_IN_YEAR, all_maximum) - all_copay
        capped = min_(previous, max_reimbursement - copay)
        return max_(where(ambiguous, capped, benefit), 0)
