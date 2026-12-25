from policyengine_us.model_api import *


class ms_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF assistance unit member"
    documentation = (
        "Monthly case membership. By default, a family member who is a citizen "
        "or qualified noncitizen and doesn't receive SSI. Set "
        "is_related_to_head_or_spouse by Mississippi's own list of relatives. "
        "An entry for one person sets everybody without an entry to false, "
        "so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 152, 192-193, 255, 457-458
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255"
    )

    def formula(person, period, parameters):
        return (
            person("ms_tanf_is_family_member", period)
            & person("is_citizen_or_legal_immigrant", period.this_year)
            & ~person("ms_tanf_receives_ssi", period)
        )
