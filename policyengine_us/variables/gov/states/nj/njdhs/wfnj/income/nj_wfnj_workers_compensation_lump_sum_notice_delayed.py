from policyengine_us.model_api import *


class nj_wfnj_workers_compensation_lump_sum_notice_delayed(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ retroactive workers' compensation notice delayed"
    documentation = (
        "Set in the award's receipt month if there is insufficient time "
        "for timely adverse-action notice for the first month after receipt."
    )
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=125"

    def formula(spm_unit, period, parameters):
        return False
