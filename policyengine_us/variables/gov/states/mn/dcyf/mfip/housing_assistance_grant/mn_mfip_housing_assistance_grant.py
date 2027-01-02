from policyengine_us.model_api import *


class mn_mfip_housing_assistance_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP housing assistance grant"
    documentation = (
        "Monthly cash on top of the MFIP grant. The law sets no rent condition. "
        "The tanf variable includes it."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
        # Section 0013.03.09: a partial month isn't prorated.
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-072967.pdf#page=6",
    )
    defined_for = "mn_mfip_housing_assistance_grant_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.housing_assistance_grant
        return p.amount
