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
    Monthly poverty guideline for the federal individual or couple MSP budget.
    The couple guideline applies when msp_tests_as_couple is true. State tier
    tests can use a different household size, effective month or rounded chart.

    Massachusetts changes its limits on March 1 from 2020, so January and
    February use the prior year's guideline there.

    Federal published gross-income limits include the $20 general exclusion.
    The federal income formula applies that exclusion to the person's income.
    """

    def formula(person, period, parameters):
        tests_as_couple = person("msp_tests_as_couple", period)
        individual_fpg, couple_fpg = msp_guidelines(person, period, parameters)
        return where(tests_as_couple, couple_fpg, individual_fpg) / MONTHS_IN_YEAR
