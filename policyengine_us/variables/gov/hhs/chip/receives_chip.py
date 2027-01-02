from policyengine_us.model_api import *


class receives_chip(Variable):
    value_type = bool
    entity = Person
    label = "Currently receives CHIP"
    definition_period = YEAR
    documentation = """
    Input variable indicating a person currently has coverage from the
    Children's Health Insurance Program. A household or a screening tool can
    use it when a person is on CHIP and the model finds them ineligible, for
    example because the family's income rose during a year of continuous
    coverage.

    This differs from chip_enrolled, which is computed based on eligibility
    and takeup. Do not fill it from a survey answer, which can name the wrong
    program.
    """
