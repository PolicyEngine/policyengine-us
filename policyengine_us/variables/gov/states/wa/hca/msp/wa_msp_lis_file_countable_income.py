from policyengine_us.model_api import *


class wa_msp_lis_file_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Monthly countable income from the SSA Extra Help file for Washington MSP"
    definition_period = MONTH
    defined_for = StateCode.WA
    unit = USD
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100"
    documentation = """
    Monthly countable income determined from the transmitted SSA application,
    after Washington’s applicable income deductions. Set
    wa_msp_has_complete_lis_file and supply the amount together with
    wa_msp_lis_file_family_size, including an explicit zero for a file with no
    countable income.
    """
