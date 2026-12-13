from policyengine_us.model_api import *


class dc_ccsp_nonrecurrent_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Nonrecurrent railroad benefits the DC Child Care Subsidy Program excludes"
    unit = USD
    definition_period = YEAR
    # Core divides annual awards across months and skips input carryover.
    calculate_output = calculate_output_divide
    default_value = 0
    documentation = (
        "Annual nonrecurrent or inconsistent Railroad Retirement Board payments "
        "outside the family's base income, such as a retroactive "
        "award. Include these payments in railroad_benefits. Leave out amounts "
        "reported in railroad_disability_benefits. Report an award entered there "
        "in no lump-sum input too, or DC deducts it twice."
    )
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=14"
