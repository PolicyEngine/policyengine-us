from policyengine_us.model_api import *


class ak_ccap_has_developmental_disability(Variable):
    value_type = bool
    entity = Person
    label = "Has a qualifying developmental disability for Alaska CCAP"
    documentation = "Under AS 47.25.095(5), a disability makes the person incapable of self-care, as verified after examination by a physician or a licensed or certified psychologist."
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = "https://www.akleg.gov/basis/statutes.asp#47.25.095"
