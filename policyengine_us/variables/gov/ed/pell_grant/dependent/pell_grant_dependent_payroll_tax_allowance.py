from policyengine_us.model_api import *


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
        "contribution and benefit base."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#g",
        "https://www.law.cornell.edu/uscode/text/26/3101",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(person, period, parameters):
        payroll = parameters(period).gov.irs.payroll
        earnings = max_(0, person("earned_income", period))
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
        return hospital_insurance + oasdi
