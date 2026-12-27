from policyengine_us.model_api import *


class md_tca_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Maryland TCA assistance unit size"
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20%281%29.doc",
    )

    def formula(spm_unit, period, parameters):
        # An undocumented immigrant can't be in the unit (COMAR 07.03.03.06
        # C(1)).
        immigration_status = spm_unit.members("immigration_status", period)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        return spm_unit("spm_unit_size", period) - spm_unit.sum(undocumented)
