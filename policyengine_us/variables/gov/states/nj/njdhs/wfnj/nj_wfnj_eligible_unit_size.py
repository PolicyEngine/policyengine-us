from policyengine_us.model_api import *


class nj_wfnj_eligible_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New Jersey WFNJ unit size after immigration eligibility"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        eligible_people = spm_unit.sum(
            spm_unit.members("is_citizen_or_legal_immigrant", year)
        )
        return min_(eligible_people, spm_unit("spm_unit_size", year))
