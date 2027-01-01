from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _co_resident_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)


class ca_capi_resource_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the California CAPI individual or couple resource limit"
    definition_period = YEAR
    defined_for = StateCode.CA
    # California Eligibility and Assistance Standards, MPP 49-040.1, .4 and .5.
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/16EAS.pdf"

    def formula(person, period, parameters):
        # MPP 49-040.1 applies the limit to the individual or couple.
        limit = parameters(period).gov.states.ca.cdss.capi.resources.limit
        # MPP 49-040.4 includes a spouse even without a fixed residence.
        spouse = _co_resident_spouse_index(person, period)
        ceiling = where(spouse >= 0, limit.couple, limit.single)
        own = person("ssi_countable_resources", period).astype(np.float64)
        assets = own + where(spouse >= 0, own[np.maximum(spouse, 0)], 0)

        # The SSI child gate excludes CAPI applicants. Reuse its parent
        # links and pension-free balances (49-040.62) with CAPI's limits.
        child = person("is_child", period)
        if np.any(child):
            month = period.first_month
            # The final grant depends on this test. Check the parent's own
            # resources and income before adding any parental excess.
            capi = (
                person("ca_capi_eligible_person", period)
                & (round_to_cents(assets) <= ceiling)
                & (
                    person("ca_capi_countable_income", month)
                    < person("ca_capi_payment_standard", month)
                )
            )
            paid = reported(person, "ca_capi_person", month)
            if np.any(paid):
                capi = where(paid, person("ca_capi_person", month) > 0, capi)
            recipient = (person("ssi", month) > 0) | capi
            balances = where(recipient, 0, person("ssi_resources_for_deeming", month))
            parents, count, _ = _ssi_parental_resource_pool(person, month, balances)
            allowance = where(count > 1, limit.couple, limit.single)
            excess = max_(0, round_to_cents(parents) - allowance)
            assets = assets + where(child, excess, 0)

        # Neither a vehicle nor a reported unit total identifies an owner.
        # Keep the unit test for those amounts without overriding known assets.
        unit = person.spm_unit.reference_entity
        supplied = unit.project(reported(unit, "ca_capi_resources", period))
        married = person.spm_unit("spm_unit_is_married", period)
        total = round_to_cents(person.spm_unit("ca_capi_resources", period))
        unit_passes = total <= where(married, limit.couple, limit.single)
        vehicle = person.spm_unit("ca_capi_countable_vehicle_value", period)
        personal_passes = round_to_cents(assets) <= ceiling
        with_vehicle = round_to_cents(assets + vehicle) <= ceiling
        return personal_passes & (unit_passes | (~supplied & with_vehicle))
