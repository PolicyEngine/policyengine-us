from policyengine_us.model_api import *


class ssi_private_insurance_helps_pay_majority_of_care(Variable):
    value_type = bool
    entity = Person
    label = "Private insurance alone or with Medicaid pays most of SSI medical care"
    definition_period = MONTH
    calculate_output = calculate_output_add
    reference = "https://www.ecfr.gov/current/title-20/section-416.414"
    documentation = """
    Private health insurance alone, or private health insurance combined with
    Medicaid, pays more than half the cost of care at the treatment facility.
    Report each covered month or supply an annual answer for all twelve months.
    Unreported months are false. Supply any actual cash payment through ssi.
    """
