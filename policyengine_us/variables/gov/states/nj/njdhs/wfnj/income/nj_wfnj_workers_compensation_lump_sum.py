from policyengine_us.model_api import *


class nj_wfnj_workers_compensation_lump_sum(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ retroactive workers' compensation award"
    documentation = (
        "Enter the available part of a recipient's retroactive workers' "
        "compensation award in the month received, after applicable "
        "earmarking and allowances. Supply recurring compensation separately."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=124"

    def formula(spm_unit, period, parameters):
        return 0
