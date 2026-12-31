from policyengine_us.model_api import *


class mn_ccap_job_search_ended(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Minnesota CCAP job search outside an employment plan has ended"
    documentation = (
        "Report each month the end-of-search work test applies. If all activity "
        "ended, also supply the end date."
    )
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/rules/3400.0040/#rule.3400.0040.8.E",
        "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=301",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(False)
