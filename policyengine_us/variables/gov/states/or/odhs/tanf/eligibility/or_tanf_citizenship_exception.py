from policyengine_us.model_api import *


class or_tanf_citizenship_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Oregon TANF citizenship requirement by an Oregon exception"
    documentation = (
        "Whether the person meets Oregon's citizenship and noncitizen status "
        "requirement in a way the federal list of qualified noncitizens leaves "
        "out, such as a domestic violence safety concern or a humanitarian "
        "parole category that Oregon names."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-120-0110",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-120-0125",
    )
