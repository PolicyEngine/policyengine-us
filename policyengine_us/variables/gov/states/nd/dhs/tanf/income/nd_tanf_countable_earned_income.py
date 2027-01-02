from policyengine_us.model_api import *


def earned_by_person(person, period):
    earnings = person("nd_tanf_countable_earned_income_person", period)
    # A stepparent's wages count in nd_tanf_stepparent_income.
    left_out = (
        person("nd_tanf_receives_ssi", period)
        | person("nd_tanf_is_left_out_child", period)
        | person("nd_tanf_is_stepparent", period)
        | person("nd_tanf_is_minor_caretakers_parent", period)
        | person("nd_tanf_is_outside_household", period)
        | person("nd_tanf_family_resources_ineligible", period)
    )
    return where(left_out, 0, earnings)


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
        return spm_unit.sum(earned_by_person(spm_unit.members, period))
