from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    from_income_year,
    worksheet_step,
)


class pell_grant_dependent_payroll_tax_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent student payroll tax allowance"
    documentation = (
        "Payroll tax allowance against a dependent student's own income "
        "(Formula A line 24, Table A1): the Medicare hospital insurance rate "
        "on income earned from work, plus the additional Medicare rate above "
        "the single-filer threshold, plus the OASDI rate on earnings up to the "
        "contribution and benefit base. With the second preceding tax year, "
        "wages are those on Form 1040 line 1z, after a 401(k) deferral and "
        "other payroll deductions."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#g",
        "https://uscode.house.gov/us/usc/t26/s3101/",
        # Income earned from work: Form 1040 line 1z and Schedule 1 lines 3 and 6.
        "https://fsapartners.ed.gov/sites/default/files/2024-2025/2024-2025_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2024-2025_application-and-verification-guide_ch2-filling-out-fafsa.pdf#page=12",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(person, period, parameters):
        def amount(year):
            payroll = parameters(year).gov.irs.payroll
            earnings = person("earned_income", year)
            if year != period:
                # Form 1040 line 1z has the wages after payroll deductions. In
                # 64-bit, so that a half dollar rounds as on the worksheet.
                earnings = earnings.astype(float) - (
                    person("employment_income", year)
                    - person("irs_employment_income", year)
                )
            earnings = max_(0, earnings)
            additional_medicare_threshold = payroll.medicare.additional.exclusion.SINGLE
            hospital_insurance = (
                earnings * payroll.medicare.rate.employee
                + max_(0, earnings - additional_medicare_threshold)
                * payroll.medicare.additional.rate
            )
            oasdi = (
                min_(earnings, payroll.social_security.cap)
                * payroll.social_security.rate.employee
            )
            return worksheet_step(person, period, hospital_insurance) + worksheet_step(
                person, period, oasdi
            )

        return from_income_year(person, period, amount)
