from policyengine_us.model_api import *


class wa_msp_lis_file_family_size(Variable):
    value_type = int
    entity = Person
    label = "Family size on the SSA Extra Help application received by Washington"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100"
    documentation = """
    Set wa_msp_has_complete_lis_file and enter the positive household size
    together with the corresponding monthly countable income when Washington
    receives an SSA Extra Help application file. Zero means there is no file to
    compare. In January 2026 use files processed under the rule effective January
    19.
    """
