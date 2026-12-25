from policyengine_us.model_api import *


class ca_calworks_receives_aid(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Considered to receive CalWORKs aid"
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    # MPP 44-315.5 and 44-315.8
    reference = "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx?ver=2024-10-31-081646-803"

    def formula(spm_unit, period, parameters):
        # Withholding a positive grant does not end recipient status. The grant
        # is never negative, so the year's sum is positive if any month's is.
        return add(spm_unit, period, ["ca_tanf_grant_before_minimum"]) > 0
