from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class il_aabd_incarcerated_full_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Confined from the first through last fiscal day for Illinois AABD"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=14727"
    documentation = """
    Supply false for a midmonth admission when the person was eligible
    on the first fiscal day. In the absence of a duration report, interpret
    a supplied monthly person flag as full-month status, then fall back to
    correctional placement in a one-person unit.
    """

    def formula(person, period, parameters):
        if has_input_for_period(person.simulation, "is_incarcerated", period):
            return person("is_incarcerated", period)
        status = person.spm_unit("il_aabd_institutional_status", period)
        return (person.spm_unit.nb_persons() == 1) & (
            status == status.possible_values.D
        )
