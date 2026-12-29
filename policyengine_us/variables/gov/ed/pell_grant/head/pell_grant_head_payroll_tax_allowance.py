from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    filers_earned_income,
    from_income_year,
    worksheet_step,
)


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
        "on a joint return). Earnings are combined over the head and spouse. "
        "With the second preceding tax year, wages are those on Form 1040 line "
        "1z, after a 401(k) deferral and other payroll deductions."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#c-2",
        "https://uscode.house.gov/us/usc/t26/s3101/",
        # Income earned from work: Form 1040 line 1z and Schedule 1 lines 3 and 6.
        "https://fsapartners.ed.gov/sites/default/files/2024-2025/2024-2025_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2024-2025_application-and-verification-guide_ch2-filling-out-fafsa.pdf#page=12",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.ed.pell_grant.sai.allowances.payroll

        def amount(year):
            payroll = parameters(year).gov.irs.payroll
            earnings = max_(0, filers_earned_income(tax_unit, period, year, parameters))
            filing_status = tax_unit("filing_status", year)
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
            return worksheet_step(
                tax_unit, period, hospital_insurance
            ) + worksheet_step(tax_unit, period, oasdi)

        return from_income_year(tax_unit, period, amount)
