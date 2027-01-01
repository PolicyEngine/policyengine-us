from policyengine_us.model_api import *


class ca_tanf_payable_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "CalWORKs grant that is payable for the month"
    documentation = (
        "The month's CalWORKs grant before take-up. A grant under the monthly minimum "
        "is withheld. SNAP counts this amount in the month it is paid."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "ca_tanf_eligible"
    reference = "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx?ver=2024-10-31-081646-803"

    def formula(spm_unit, period, parameters):
        grant = spm_unit("ca_tanf_grant_before_minimum", period)
        p = parameters(period).gov.states.ca.cdss.tanf.cash
        if hasattr(p, "minimum_grant"):
            # MPP 44-315.5 applies to each month's final grant, including
            # special needs. Allow one float32 step for rounding.
            minimum = np.nextafter(np.float32(p.minimum_grant), np.float32(0))
            grant = where(grant >= minimum, grant, 0)
        return grant
