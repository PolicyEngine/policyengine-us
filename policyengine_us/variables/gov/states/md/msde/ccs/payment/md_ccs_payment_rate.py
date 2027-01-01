from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_provider_type import (
    MDCCSProviderType,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class md_ccs_payment_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) weekly payment rate"
    definition_period = MONTH
    defined_for = "md_ccs_eligible_child"
    documentation = (
        "COMAR 13A.14.06.11 B–D specifies how to prorate full-time rates. "
        "The model uses the separate provider rate schedules in the payment "
        "parameters, which differ from the dollar amounts printed in COMAR."
    )
    reference = "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.msde.ccs.payment
        provider_type = person("md_ccs_provider_type", period)
        age_group = person("md_ccs_age_group", period)
        service_unit = person("md_ccs_service_unit", period)
        region = person.household("md_ccs_region", period)

        # Rate tables store UNIT_3 base rates (three units of service per day).
        # COMAR 13A.14.06.11.B(3), .11.C(2), .11.D direct: scale by
        # unit_count / UNIT_3 to derive UNIT_2 (2/3) and UNIT_1 (1/3) rates.
        unit_share = p.unit_count[service_unit] / p.unit_count["UNIT_3"]
        center_rate = p.formal.licensed_center[region][age_group] * unit_share
        family_rate = p.formal.licensed_family[region][age_group] * unit_share

        # Use Maryland's first county for missing or invalid entries and other states.
        county = entered_county_str(person.household, period)
        in_md = person.household("state_code_str", period) == "MD"
        safe_county = where(in_md & (county != "UNKNOWN"), county, "ALLEGANY_COUNTY_MD")
        informal_rate = p.informal.rates[safe_county][age_group] * unit_share

        return select(
            [
                provider_type == MDCCSProviderType.LICENSED_CENTER,
                provider_type == MDCCSProviderType.LICENSED_FAMILY,
                provider_type == MDCCSProviderType.INFORMAL,
                provider_type == MDCCSProviderType.NONE,
            ],
            [center_rate, family_rate, informal_rate, 0],
        )
