from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)


class ca_capi_resource_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the California CAPI individual or couple resource limit"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/Portals/9/CAPI/CAPI_Regulations-Accessible.pdf#page=36"
    )

    def formula(person, period, parameters):
        # MPP 49-040.1 applies the limit to the individual or couple.
        limit = parameters(period).gov.states.ca.cdss.capi.resources.limit
        spouse = _ssi_spouse_index(person, period) >= 0
        assets = _ssi_couple_total(
            person, period, person("ssi_countable_resources", period)
        )
        # Vehicle ownership is only recorded for the household. Count the
        # existing vehicle amount once, even when both spouses apply.
        resources = assets + person.spm_unit("ca_capi_countable_vehicle_value", period)
        unit = person.spm_unit.reference_entity
        supplied = reported(unit, "ca_capi_resources", period)
        resources = where(
            unit.project(supplied),
            person.spm_unit("ca_capi_resources", period),
            resources,
        )
        return round_to_cents(resources) <= where(spouse, limit.couple, limit.single)
