from policyengine_us.model_api import *


class ca_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Cash Benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx",
    )

    def formula(spm_unit, period, parameters):
        grant = spm_unit("ca_tanf_grant_before_minimum", period)
        p = parameters(period).gov.states.ca.cdss.tanf.cash
        if not hasattr(p, "minimum_grant"):
            return grant

        # MPP 44-315.5 applies to the final monthly grant, including special
        # needs. Allow one float32 step for rounding at the annual boundary.
        minimum = np.float32(p.minimum_grant * MONTHS_IN_YEAR)
        return where(grant >= np.nextafter(minimum, np.float32(0)), grant, 0)
