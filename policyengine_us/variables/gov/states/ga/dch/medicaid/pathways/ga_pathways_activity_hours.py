from policyengine_us.model_api import *
from policyengine_us.tools.sparse_overrides import with_reported_value
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.meets_snap_abawd_work_requirements import (
    meets_snap_abawd_work_activity,
)


class ga_pathways_activity_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = "hour"
    label = "Credited monthly activity hours for Georgia Pathways"
    documentation = (
        "The calculation adds four weeks of usual work, monthly community service "
        "and work-program hours, and the hours Georgia credits for higher or "
        "vocational education. Full-time college students meet the whole "
        "requirement. From October 2025, so do people entered as SNAP work program "
        "or workfare participants who meet the SNAP work rule for adults without "
        "dependents (SNAP Works). For earlier months, enter their hours as "
        "work-program hours. "
        "An entry here replaces the whole calculation, so enter the month's total, "
        "work included. Work it out by hand for activities the model has no input "
        "for: job readiness, such as GED classes, life skills or rehabilitation "
        "(no more than six weeks in any 12 months); a hospital or skilled nursing "
        "stay at application (4 hours a day); and the Georgia Vocational "
        "Rehabilitation Agency program (80 hours while accepted or compliant). "
        "Structured care of a relative through Georgia's EDWP or SOURCE program "
        "counts as community service. At application Georgia verifies the latest "
        "four weeks available within the eight weeks before it, so enter verified "
        "hours when work varies. Enter each month separately, because an entry for a year is "
        "spread over its months. With an axis or an array, enter hours for everyone "
        "in the simulation: anyone left out counts as 0."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=18",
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
        # A stored 0.01 falls just below the lowest credit band until rounded.
        credits = np.round(
            person("ga_pathways_education_credit_hours", period).astype(float), 2
        )
        # Chart 2256.2: a full-time academic workload meets the requirement.
        education = where(
            person("is_full_time_college_student", year),
            p.required_hours,
            p.education_hours.calc(credits),
        )
        education_type = person("ga_pathways_education_type", period)
        ordinary_vocational = (
            education_type == education_type.possible_values.VOCATIONAL_TRAINING
        )
        prior_months = person("ga_pathways_prior_vocational_training_months", period)
        education = where(
            ordinary_vocational & (prior_months >= p.vocational_training_month_limit),
            0,
            education,
        )
        hours = work + service + training + education

        # From October 2025, compliant participation through a SNAP work activity
        # satisfies the Pathways requirement. A SNAP exemption or enrollment alone
        # does not.
        snap_participant = person("is_snap_work_program_participant", period) | person(
            "is_snap_workfare_participant", year
        )
        if p.snap_work_activity_counts and snap_participant.any():
            compliant = snap_participant & meets_snap_abawd_work_activity(
                person, period, parameters
            )
            hours = max_(hours, compliant * p.required_hours)
        return with_reported_value(person, period, "ga_pathways_activity_hours", hours)
