from policyengine_us.model_api import *


class mo_tanf_qualifies_for_two_thirds_disregard(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF earner gets the two-thirds disregard"
    definition_period = MONTH
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.mo.dss.tanf.earned_income_disregard.two_thirds_disregard
        months_used = person("mo_tanf_two_thirds_disregard_months_used", period)
        # RSMo 208.040.5(1) gives the disregard "only to recipients of cash
        # assistance who obtain employment". A person who fails the
        # immigration rules is not a recipient, even when their child is.
        recipient = person("mo_tanf_immigration_status_eligible", period)
        off_assistance = person("mo_tanf_employment_started_off_assistance", period)
        # DSS Manual 0210.015.30.20 resumes the disregard for the same job
        # after a paid month with it "in any one of the last four months".
        # Enrollment alone does not reopen that window. It decides only for
        # an earner with no such earlier month.
        months_since = person(
            "mo_tanf_months_since_two_thirds_disregard_with_grant", period
        )
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        in_window = where(
            months_since > 0, months_since <= p.reinstatement_months, enrolled
        )
        return recipient & ~off_assistance & in_window & (months_used < p.max_months)
