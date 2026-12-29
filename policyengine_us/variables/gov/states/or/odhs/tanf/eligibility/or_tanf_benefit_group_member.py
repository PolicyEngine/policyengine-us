from policyengine_us.model_api import *


class or_tanf_benefit_group_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    label = "Oregon TANF benefit group member"
    documentation = (
        "Whether Oregon TANF pays benefits for the person: a need group member "
        "who meets the citizenship requirement. Before April 2017 the model "
        "counts everyone in the unit."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750"
    )

    def formula_2017_04_01(person, period, parameters):
        return person("or_tanf_need_group_member", period) & person(
            "or_tanf_citizenship_eligible_person", period
        )
