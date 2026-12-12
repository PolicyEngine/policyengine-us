from policyengine_us.model_api import *


class wa_msp_countable_social_security_cola(Variable):
    value_type = float
    entity = Person
    label = "Social Security COLA included in Washington MSP monthly countable income"
    definition_period = MONTH
    defined_for = StateCode.WA
    unit = USD
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100"
    documentation = """
    The increase in the applicant’s monthly countable income attributable to the
    January Social Security COLA, including any counted spouse amount. Use the
    countable increment after SSI exclusions and deeming. The annual Social Security
    total alone does not identify the prior benefit rate, first entitlement, or how
    much of the increase was counted. Washington disregards this amount through
    March.
    """
