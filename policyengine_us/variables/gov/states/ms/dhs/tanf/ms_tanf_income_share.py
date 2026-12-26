from policyengine_us.model_api import *


class ms_tanf_income_share(Variable):
    value_type = float
    entity = Person
    label = "Share of a person's income in the Mississippi TANF budget"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # PDF pages 255, 457-458, 481-482
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=255",
    )
    documentation = """
    The share is 1 for an assistance unit member, and other rules take out
    student earnings and deductions. It is 0 for a person on SSI. A family
    member who is left out for immigration status counts in part: their income
    is divided by the number of members plus such people, and the members' part
    counts. In the manual's example, two-thirds counts for a unit of three with
    one person left out. Child support for a child in the unit doesn't follow
    this share. If ms_tanf_case_is_unsettled is true, this holds for every
    relative who is left out for immigration status. The model doesn't cover
    other reasons for leaving out a family member.
    """

    def formula(person, period, parameters):
        year = period.this_year
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        required = where(
            person.spm_unit("ms_tanf_case_is_unsettled", period),
            person("is_related_to_head_or_spouse", year),
            person("ms_tanf_is_family_member", period)
            & ~person("ms_tanf_receives_ssi", period),
        )
        left_out = ~in_unit & required & ~person("is_citizen_or_legal_immigrant", year)
        members = person.spm_unit("ms_tanf_assistance_unit_size", period)
        divisor = max_(members + person.spm_unit.sum(left_out), 1)
        return where(in_unit, 1, where(left_out, members / divisor, 0))
