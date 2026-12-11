from policyengine_us.model_api import *


class pell_grant_head_payroll_tax_allowance(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Pell Grant head payroll tax allowance"
    documentation = (
        "Payroll tax allowance against the income of a dependent student's "
        "parents, or of an independent student and spouse, under the Student "
        "Aid Index formula (Tables A1, B1 and C1): the Medicare hospital "
        "insurance rate on all income earned from work, plus the additional "
        "Medicare rate above the filing-status threshold, plus the OASDI rate "
        "on earnings up to the contribution and benefit base (twice the base "
        "on a joint return). Earnings are combined over the head and spouse."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#c_2",
        "https://www.law.cornell.edu/uscode/text/26/3101",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        payroll = parameters(period).gov.irs.payroll
        p = parameters(period).gov.ed.pell_grant.sai.allowances.payroll
        earnings = max_(0, tax_unit("tax_unit_earned_income", period))
        filing_status = tax_unit("filing_status", period)
        additional_medicare_threshold = payroll.medicare.additional.exclusion[
            filing_status
        ]
        hospital_insurance = (
            earnings * payroll.medicare.rate.employee
            + max_(0, earnings - additional_medicare_threshold)
            * payroll.medicare.additional.rate
        )
        joint = filing_status == filing_status.possible_values.JOINT
        base = payroll.social_security.cap * where(
            joint, p.joint_oasdi_base_multiple, 1
        )
        oasdi = min_(earnings, base) * payroll.social_security.rate.employee
        return hospital_insurance + oasdi
