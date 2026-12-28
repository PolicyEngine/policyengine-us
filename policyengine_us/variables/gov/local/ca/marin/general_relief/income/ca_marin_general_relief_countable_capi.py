from policyengine_us.model_api import *


class ca_marin_general_relief_countable_capi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "CAPI counted for Marin County General Relief"
    definition_period = YEAR
    defined_for = "in_marin"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=21"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        capi = person("ca_capi_person", period)
        # Section 4.6.3 gives unmarried partners separate cases.
        case_without_capi = person("ca_marin_general_relief_case_capi", period) == 0
        eligible_months = person(
            "ca_marin_general_relief_eligible_person", period, options=[ADD]
        )
        separate_case = spm_unit.any((eligible_months > 0) & case_without_capi)
        # Keep the resource-tested payment when no recipient is identified.
        identified = spm_unit.any(capi > 0)
        return where(identified & separate_case, 0, spm_unit("ca_capi", period))
