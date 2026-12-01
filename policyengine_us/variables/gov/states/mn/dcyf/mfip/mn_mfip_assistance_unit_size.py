from policyengine_us.model_api import *


class mn_mfip_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Number of people used for the Minnesota MFIP payment standard"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.5"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        applicants = spm_unit.any(person("mn_mfip_family_member", period))
        recipients = spm_unit.sum(person("mn_mfip_payment_member", period))
        # Standalone standards remain available for hypothetical SPM units.
        return where(
            applicants, max_(recipients, 1), spm_unit("spm_unit_size", period.this_year)
        )
