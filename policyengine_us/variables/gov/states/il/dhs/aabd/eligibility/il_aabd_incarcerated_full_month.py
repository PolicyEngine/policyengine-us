from policyengine_us.model_api import *


class il_aabd_incarcerated_full_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "In custody from the first through the last day of the fiscal month for Illinois AABD"
    default_value = False
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=14727"
    documentation = """
    Leave this out or enter false for a month in which custody began or ended
    partway through the fiscal month. Neither current custody nor unit status D
    establishes confinement for the full month.
    """
