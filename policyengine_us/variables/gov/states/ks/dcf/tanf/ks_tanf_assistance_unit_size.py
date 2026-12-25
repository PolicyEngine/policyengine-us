from policyengine_us.model_api import *


class ks_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Kansas TANF assistance unit size"
    documentation = (
        "For the whole year: SSI in any month excludes a person. The Kansas "
        "TANF tests, standard and grant read ks_tanf_monthly_assistance_unit_size "
        "instead, so set that one to change them."
    )
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-100",
    )

    def formula(spm_unit, period, parameters):
        # Per KEESM 4113: SSI recipients are excluded from the TAF assistance
        # unit, "excluded from the benefits and the household size."
        return spm_unit.sum(
            spm_unit.members("ks_tanf_is_assistance_unit_member", period)
        )
