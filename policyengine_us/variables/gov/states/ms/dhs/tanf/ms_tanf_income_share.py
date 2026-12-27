from policyengine_us.model_api import *


class ms_tanf_income_share(Variable):
    value_type = float
    entity = Person
    label = "Share of a person's income in the Mississippi TANF budget"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 255, 457-458, 481
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255",
    )
    documentation = """
    All income of an assistance unit member counts. A required family member who
    is left out for immigration status counts in part: their income is divided
    by the number of members plus such people, and the members' part counts. In
    the manual's example with two members, $2,000 of $3,000 counts. The model
    doesn't cover other reasons for leaving out a required member.
    """

    def formula(person, period, parameters):
        year = period.this_year
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        left_out = (
            ~in_unit
            & person("is_related_to_head_or_spouse", year)
            & ~person("is_citizen_or_legal_immigrant", year)
        )
        members = person.spm_unit("ms_tanf_assistance_unit_size", period)
        divisor = max_(members + person.spm_unit.sum(left_out), 1)
        return where(in_unit, 1, where(left_out, members / divisor, 0))
