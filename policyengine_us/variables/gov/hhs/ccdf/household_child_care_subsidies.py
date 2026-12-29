from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
)


class household_child_care_subsidies(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care subsidies counted in household benefits"
    documentation = (
        "Child care subsidies up to the family's pre-subsidy bill for child "
        "care and after-school care. A payment above a provider's bill goes "
        "to that provider, not the family, and pays none of another "
        "provider's bill. With no bill recorded, the whole subsidy counts. "
        "In Vermont, the payment for a child whose charge is entered as zero "
        "doesn't. Florida School Readiness covers only regular care, and gives "
        "no credit without a regular bill. Other aid entered in the total can "
        "cover after-school care. Families outside School Readiness should "
        "enter fl_sr as zero."
    )
    unit = USD
    reference = (
        # PDF pages 1-2
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf#page=1",
        # PDF pages 1, 4 and 6
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition%20(1).pdf#page=1",
        # PDF pages 1, 2 and 7
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        subsidies = spm_unit("child_care_subsidies", period)
        regular = get_childcare_bill(spm_unit, period)
        attributed_months = spm_unit(
            "co_ccap_aggregate_childcare_for_eligible_children",
            period,
            options=[ADD],
        )
        if np.any(attributed_months):
            # The ordinary allocation drops the bill when every covered child
            # is past its age limit, as when an authorization continues past a
            # birthday. Replace just the flagged months' share, since both
            # bills are annual.
            colorado = spm_unit.household("state_code", period) == StateCode.CO
            total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            share = attributed_months / MONTHS_IN_YEAR
            regular = where(
                colorado & (attributed_months > 0),
                total * share + regular * (1 - share),
                regular,
            )
        # Colorado's subsidy pays for after-school care too (co_ccap_subsidy).
        bill = regular + add(spm_unit, period, ["after_school_expenses"])
        # What a provider collects above its child care bill can still pay that
        # child's after-school bill.
        person = spm_unit.members
        above_bills = spm_unit("child_care_subsidies_above_provider_bills", period)
        after_school_paid = spm_unit.sum(
            min_(
                person("vt_ccfap_payment_above_bill", period),
                person("after_school_expenses", period),
            )
        )
        kept_by_providers = max_(above_bills - after_school_paid, 0)
        # Free care leaves nothing for the family. Its provider keeps the payment.
        for_family = subsidies - kept_by_providers
        # Florida School Readiness pays none of an after-school bill.
        in_florida = spm_unit.household("state_code", period) == StateCode.FL
        if np.any(in_florida):
            payment = spm_unit("fl_sr", period)
            school_readiness = in_florida & (payment > 0)
            covered = min_(for_family, payment - above_bills)
            for_family = for_family - where(
                school_readiness & (regular > 0), max_(covered - regular, 0), 0
            )
            # Preserve the no-bill treatment, including for dataset inputs.
            bill = where(school_readiness & (regular <= 0), regular, bill)
        return where(bill > 0, min_(for_family, bill), for_family)
