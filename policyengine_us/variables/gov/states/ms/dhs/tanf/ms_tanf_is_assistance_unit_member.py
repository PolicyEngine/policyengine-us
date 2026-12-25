from policyengine_us.model_api import *


class ms_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF assistance unit member"
    documentation = (
        "Monthly case membership. When membership is unavailable, use "
        "relationship to the household head or spouse within the SPM unit. "
        "An entry for one person sets everybody without an entry to false, "
        "so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=457"

    def formula(person, period, parameters):
        return person("is_related_to_head_or_spouse", period.this_year)
