from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_death_benefits(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate death benefit payments"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Gross life insurance death benefits for PA-1000 line 11e. If also "
        "reported in life_insurance_benefits, this amount identifies its death "
        "benefit portion. Supply other life insurance proceeds only if they "
        "are not already included in federal gross income."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8"
    )
