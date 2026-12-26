from policyengine_us.model_api import *


class nd_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm",
        # N.D.A.C. 75-02-01.2-40 and -51, PDF pages 31, 36-37
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=31",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        earnings = person("nd_tanf_countable_earned_income_person", period)
        excluded = person("nd_tanf_receives_ssi", period) | person(
            "nd_tanf_family_resources_ineligible", period
        )
        return spm_unit.sum(where(excluded, 0, earnings))
