from policyengine_us.model_api import *


class md_tca_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA maximum benefit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.17.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20(1).doc",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("md_tca_assistance_unit_size", period)
        p = parameters(period).gov.states.md.tca.maximum_benefit
        # The payment schedule starts at one member.
        capped_size = min_(max_(size, 1), p.max_table_size)
        additional_size = max_(size - capped_size, 0)
        standard = p.main[capped_size] + p.additional * additional_size
        # Nobody is left to pay when the unit has no members.
        return where(size > 0, standard, 0)
