from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def enrolled(person, period):
    enrollment = (
        person("is_full_time_college_student", period)
        | person("is_part_time_college_student", period)
        | person("is_in_secondary_school", period)
        | person("technical_institution_student", period)
    )

    # These legacy inputs also have age-based defaults. Count only
    # the values supplied for this year.
    branch = person.simulation.branch_name
    for name in ("is_in_k12_school", "is_full_time_student"):
        value = person(name, period)
        if period in person.get_holder(name).get_input_periods(branch):
            enrollment |= value
    return enrollment & ~person("co_ccap_in_ineligible_education", period)


def in_eligible_education(person, period):
    """Each person's own entry, or else the enrollment that the person reports.

    Once one person has an entry, Core stores false for everybody without one.
    """
    name = "co_ccap_in_eligible_education"
    studies = person(name, period)
    if not has_input_for_period(person.simulation, name, period):
        return studies
    return where(reported(person, name, period), studies, enrolled(person, period))


class co_ccap_in_eligible_education(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in education or training that counts as a Colorado Child Care Assistance Program activity"
    documentation = (
        "Defaults to reported K-12, secondary school or equivalent, technical "
        "training, full-time student, or full- or part-time college enrollment. "
        "For graduate school or a second bachelor's degree, set "
        "co_ccap_in_ineligible_education to true. Set this variable to true "
        "for other qualifying basic education or training. Entering it for "
        "one person shows false here for anyone without an entry, but the "
        "activity test still counts their reported enrollment. Use "
        "co_ccap_education_weeks_remaining to report when the county "
        "allotment for the activity runs out."
    )
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        # PDF pages 3, 20-21
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=3",
        # PDF pages 4, 39-40
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=4",
    )

    def formula(person, period, parameters):
        return enrolled(person, period)
