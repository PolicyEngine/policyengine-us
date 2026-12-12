from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_guidelines,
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

    Massachusetts changes its limits on March 1 from 2020, so January and
    February use the prior year's guideline there.

    Note: Published Medicare.gov limits are $20/month higher than raw FPL
    because they include the $20 general income exclusion in the threshold.
    Our implementation applies the $20 exclusion to income instead, which
    is mathematically equivalent: (income - $20) <= FPL == income <= (FPL + $20)
    """

    def formula(person, period, parameters):
        # MSP uses individual (1 person) or couple (2 persons) FPG,
        # not the full SPM unit size.
        # Note: These are raw FPL values. Published limits are $20 higher
        # because we apply the $20 exclusion to income (msp_countable_income)
        # rather than adding it to the threshold.
        tests_as_couple = person("msp_tests_as_couple", period)
        individual_fpg, couple_fpg = msp_guidelines(person, period, parameters)
        return where(tests_as_couple, couple_fpg, individual_fpg) / MONTHS_IN_YEAR
