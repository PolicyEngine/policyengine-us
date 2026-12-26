from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_annual_fpg,
)


class msp_fpg(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "MSP Federal Poverty Guideline"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396d#p",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
    )
    documentation = """
    The monthly Federal Poverty Guideline used for MSP eligibility is based on
    individual or couple status, not the full household/SPM unit size.
    Per 42 U.S.C. 1396d(p), MSP income limits are based on the federal
    poverty line for a family of the size involved. The family is two people
    when msp_tests_as_couple is true, and one otherwise.

    Note: Published Medicare.gov limits are $20/month higher than raw FPL
    because they include the $20 general income exclusion in the threshold.
    Our implementation applies the $20 exclusion to income instead, which
    is mathematically equivalent: (income - $20) <= FPL == income <= (FPL + $20)
    """

    def formula(person, period, parameters):
        return msp_annual_fpg(person, period, parameters) / MONTHS_IN_YEAR
