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
        benefit = 0
        for month in period.get_subperiods(MONTH):
            grant = spm_unit("ca_tanf_grant_before_minimum", month)
            p = parameters(month).gov.states.ca.cdss.tanf.cash
            if hasattr(p, "minimum_grant"):
                # MPP 44-315.5 applies to each month's final grant, including
                # special needs. Allow one float32 step for rounding.
                minimum = np.nextafter(np.float32(p.minimum_grant), np.float32(0))
                grant = where(grant >= minimum, grant, 0)
            benefit = benefit + grant
        return benefit
