from policyengine_us.model_api import *


class or_tanf_need_group_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Oregon TANF need group member"
    documentation = (
        "Whether the person's income and needs count for Oregon TANF. A person "
        "who receives SSI cash is left out. Before July 2020 the model counts "
        "everyone in the unit."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0530",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0630",
    )

    def formula_2020_07_01(person, period, parameters):
        return ~((person("ssi", period) > 0) | person("receives_ssi", period))
