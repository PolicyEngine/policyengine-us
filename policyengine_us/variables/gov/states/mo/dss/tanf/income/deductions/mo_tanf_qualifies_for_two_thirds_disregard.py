from policyengine_us.model_api import *


class mo_tanf_qualifies_for_two_thirds_disregard(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF earner meets the two-thirds disregard employment and receipt rules"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )

    def formula(person, period, parameters):
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        started_off_assistance = person(
            "mo_tanf_employment_started_off_assistance", period
        )
        months_since = person(
            "mo_tanf_months_since_two_thirds_disregard_with_grant", period
        )
        # DSS Manual 0210.015.30.20 permits reinstatement after paid use
        # in any of the four preceding months.
        recently_received = (months_since > 0) & (months_since <= 4)
        return ~started_off_assistance & (enrolled | recently_received)
