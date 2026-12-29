from policyengine_us.model_api import *


class ssi_medicaid_pays_for_care(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid makes a payment for SSI medical facility care"
    definition_period = MONTH
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
    reference = "https://www.govinfo.gov/content/pkg/STATUTE-86/pdf/STATUTE-86-Pg1329.pdf#page=139"
    documentation = """
    Supply for the original Title XIX payment exception at the start of SSI
    in January 1974. Report majority coverage with the separate majority input.
    """
