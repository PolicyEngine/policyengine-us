from policyengine_us.model_api import *


class ca_liheap_liquid_heating_covered(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "California LIHEAP ordinary liquid heating policy coverage, not eligibility"
    defined_for = StateCode.CA
    reference = (
        # PDF pages 198-201
        "https://www.csd.ca.gov/Shared%20Documents/2027-Final-LIHEAP-State-Plan.pdf#page=198",
        # PDF pages 185-188
        "https://www.csd.ca.gov/Shared%20Documents/2026-Final-LIHEAP-State-Plan.pdf#page=185",
        # CSD 43 Energy Intake Form (Rev. 10/2022)
        "https://www.eldoradocounty.ca.gov/files/assets/county/v/1/documents/services/assistance-programs/heap-application-new.pdf#page=5",
        # PDF pages 191,233-234
        "https://maderacap.org/wp-content/uploads/2025/10/Agenda-and-Packet-for-October-9-2025-Updated.pdf#page=191",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.csd.liheap.eligibility
        heating_type = spm_unit("heating_type", period)
        liquid_heat = np.isin(heating_type.decode_to_str(), p.liquid_heating_fuels)
        # The county base amounts cover all 58 counties. A false result means
        # the ordinary liquid component is unsupported: in Madera, a zero-income
        # or over-100% burden household has no burden group.
        return liquid_heat & (spm_unit("ca_liheap_energy_burden_group", period) > 0)
