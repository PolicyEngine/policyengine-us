from policyengine_us.model_api import *


class il_aabd_incarcerated_full_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Confined from the first through last fiscal day for Illinois AABD"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=14727"
    documentation = """
    Enter il_aabd_incarcerated_full_month as false for a partial month
    when the person was eligible on the first fiscal day. Otherwise, either
    is_incarcerated or status D in a one-person unit indicates full-month custody.
    """

    def formula(person, period, parameters):
        incarcerated = person("is_incarcerated", period)
        status = person.spm_unit("il_aabd_institutional_status", period)
        singleton_in_custody = (person.spm_unit.nb_persons() == 1) & (
            status == status.possible_values.D
        )
        return incarcerated | singleton_in_custody
