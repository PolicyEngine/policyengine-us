from policyengine_us.model_api import *


class or_erdc_filing_group_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Oregon ERDC filing group size"
    documentation = (
        "Covers the first application in the SPM unit only. When several "
        "families apply, or_erdc adds the payments of all of them."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("or_erdc_filing_group_member", period)
        # Preserve an entered size for a stand-alone schedule lookup.
        return where(
            spm_unit.nb_persons() == 1,
            spm_unit("spm_unit_size", period.this_year) * spm_unit.sum(member),
            spm_unit.sum(member),
        )
