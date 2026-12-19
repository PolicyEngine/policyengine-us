from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._co_denver_property_tax_relief_scaled_amount import (
    co_denver_property_tax_relief_applicants,
)


class has_co_denver_dhs_elderly_disabled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Denver property tax relief applicant meets the age or disability test"
    documentation = (
        "From 2025, identifies the housing payer and their married spouse "
        "(falling back to tax-unit head/spouse when housing payments are "
        "omitted) and checks full-year age 62+ or qualifying benefit disability."
    )
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        elderly = person("is_co_denver_dhs_elderly", period)
        disabled = person("is_disabled", period)
        return spm_unit.any(elderly | disabled)

    def formula_2025(spm_unit, period, parameters):
        person = spm_unit.members
        payer = (person("real_estate_taxes", period) > 0) | (person("rent", period) > 0)
        applicant = co_denver_property_tax_relief_applicants(spm_unit, period, payer)
        elderly = person("is_co_denver_dhs_elderly", period)
        disabled = person("is_co_denver_dhs_disabled", period)
        return spm_unit.any(applicant & (elderly | disabled))
