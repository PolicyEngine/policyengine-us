from policyengine_us.model_api import *


def support_disregard(spm_unit, period, parameters, reserved=0):
    """Support disregarded in a month, with part of each cap already reserved.

    The Appropriation Act disregards child support up to its cap. Under the
    manual, spousal support paid under the same order shares that cap. The
    regulation disregards up to its own cap of child and spousal support
    together. A dollar counts toward both caps, so the unit gets the larger
    amount, never the sum.
    """
    p = parameters(period).gov.states.va.dss.tanf.income.deductions
    child_support = max_(spm_unit("va_tanf_child_support_received", period), 0)
    # DCSE's own payment to the family uses the month's disregard first.
    used_by_dcse = spm_unit("va_tanf_support_disregard_used_by_dcse", period)
    reserved = reserved + max_(used_by_dcse, 0)
    member = spm_unit.members("va_tanf_is_assistance_unit_member", period)
    alimony = add(spm_unit.members, period, ["alimony_income"])
    spousal_support = max_(spm_unit.sum(where(member, alimony, 0)), 0)
    same_order = spm_unit("va_tanf_spousal_support_paid_with_child_support", period)
    shares_child_cap = min_(max_(same_order, 0), spousal_support)
    under_act = min_(
        child_support + shares_child_cap, max_(p.child_support - reserved, 0)
    )
    under_regulation = min_(
        child_support + spousal_support,
        max_(p.child_or_spousal_support - reserved, 0),
    )
    return max_(under_act, under_regulation)


class va_tanf_child_support_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia TANF child and spousal support disregard for eligibility"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # Item 327(B)
        "https://budget.lis.virginia.gov/item/2025/1/HB1600/Chapter/1/327/",
        # 22VAC40-295-50(B)(23)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
        # TANF Manual 305.4, PDF pages 61, 73-74
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61",
    )

    def formula_2004_09(spm_unit, period, parameters):
        return support_disregard(spm_unit, period, parameters)
