from policyengine_us.model_api import *


class fl_tca_is_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Is enrolled in Florida Temporary Cash Assistance"
    definition_period = MONTH
    reference = "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html"
    documentation = """
    A current participant under section 414.095(11)(a)1. By default, a person
    who received Florida TCA this month, or whose family is enrolled in TANF
    this month. The family's report doesn't say who was in the assistance group.
    An entry for one person sets everybody without an entry to false, so enter
    it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        received = person("fl_tca_received_cash_assistance", period)
        return received | person.spm_unit("is_tanf_enrolled", period)
