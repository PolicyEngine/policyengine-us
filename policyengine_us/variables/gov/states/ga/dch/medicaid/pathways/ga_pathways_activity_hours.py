from policyengine_us.model_api import *


class ga_pathways_activity_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = "hour"
    label = "Credited monthly activity hours for Georgia Pathways"
    documentation = (
        "Use verified hours when available. Otherwise, four weeks of usual work, "
        "monthly community service and work-program hours, and credits for higher or "
        "vocational education are counted. Report the total credited hours directly "
        "for other approved activities or fluctuations in work. Active GVRA or "
        "qualifying SNAP Works participation satisfies the full hours requirement."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/",
        "https://pathways.georgia.gov/community-engagement/community-engagement-resources",
    )

    def formula_2023_07(person, period, parameters):
        p = parameters(period).gov.states.ga.dch.medicaid.pathways
        year = period.this_year
        usual_hours = person("weekly_hours_worked", year)
        last_week = person("hours_worked_last_week", year)
        work = where(usual_hours > 0, usual_hours, last_week) * p.verification_weeks
        service = person("medicaid_community_engagement_community_service_hours", year)
        training = person("medicaid_community_engagement_work_program_hours", year)
        credits = person("ga_pathways_education_credit_hours", period)
        education = where(
            (credits == 0) & person("is_full_time_college_student", year),
            p.required_hours,
            p.education_hours.calc(credits),
        )
        return work + service + training + education
