from policyengine_us.model_api import *


class has_co_denver_dhs_elderly_disabled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Denver property tax relief applicant meets the age or disability test"
    documentation = (
        "The tax unit head or spouse represents the homeowner or renter. "
        "Annual age and disability stand in for full-year status."
    )
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        elderly = person("is_co_denver_dhs_elderly", period)
        disabled = person("is_disabled", period)
        return spm_unit.any(head_or_spouse & (elderly | disabled))
