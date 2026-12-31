from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_death_benefits(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania rebate death benefit payments"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Gross life insurance death benefits for PA-1000 line 11e. Defaults "
        "to life_insurance_benefits for legacy inputs. Supply zero when that "
        "input contains only other proceeds. Use "
        "pa_property_tax_or_rent_rebate_death_benefits_overlap to identify "
        "payments counted in both inputs. For other proceeds outside federal "
        "gross income, use life_insurance_benefits."
    )
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8"
    )
