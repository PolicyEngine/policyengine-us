from policyengine_us.model_api import *


class ky_ccap_is_applicant_or_responsible_adult(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky CCAP applicant or responsible adult"
    definition_period = MONTH
    defined_for = StateCode.KY
    documentation = (
        "For the CCAP income calculation, set this to true for the applicant "
        "or another resident natural parent, adoptive parent, stepparent, or "
        "spouse of a caregiver acting in loco parentis. Set it to false for "
        "other members. When omitted, tax unit heads and spouses are used "
        "as an approximation."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=3"

    def formula(person, period, parameters):
        return person("is_tax_unit_head_or_spouse", period.this_year)
