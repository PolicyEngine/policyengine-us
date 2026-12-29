from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_death_benefits_overlap(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate death benefits included in life insurance proceeds"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Death benefits included in both life_insurance_benefits and the "
        "Pennsylvania rebate death benefits input. By default, when the "
        "general total can contain the entire death benefit, it does. "
        "Otherwise the payments are treated as separate. Supply zero for "
        "separate payments or supply the shared amount for partial overlap."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8"
    )
