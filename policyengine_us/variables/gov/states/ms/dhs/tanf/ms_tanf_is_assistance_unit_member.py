from policyengine_us.model_api import *


class ms_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF assistance unit member"
    documentation = (
        "Monthly case membership. By default, a person who is related to the "
        "head or spouse and is a citizen or qualified noncitizen. Set "
        "is_related_to_head_or_spouse by Mississippi's own list of relatives. "
        "An entry for one person sets everybody without an entry to false, "
        "so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 255, 457-458
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255"
    )

    def formula(person, period, parameters):
        year = period.this_year
        related = person("is_related_to_head_or_spouse", year)
        return related & person("is_citizen_or_legal_immigrant", year)
