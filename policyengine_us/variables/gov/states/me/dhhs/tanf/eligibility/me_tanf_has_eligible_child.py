from policyengine_us.model_api import *


class me_tanf_has_eligible_child(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF unit meets child age and attendance requirements"
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3",
        # Rule 118A, chapter II, E(1): a child lives with a specified relative.
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=83",
    )
    defined_for = StateCode.ME

    def formula_1997_06_12(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        child = person("me_tanf_is_dependent_child", period)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        # Keep the school-only presumption through the year a pupil turns
        # 19. The actual child age limits use the month of assistance.
        january_age = person("age_in_month", year.first_month)
        below_federal_limit = january_age < age_limit.federal_student
        # From 19 on, a pupil needs full-time attendance and a relative in the unit.
        # For a pregnant pupil the school entry alone counts, because without an entry
        # of full-time attendance the model can't tell.
        # NOTE: The model has no child-only amount for a pupil whose relatives are
        # all ineligible noncitizens, so that pupil doesn't count.
        # A full-time answer elsewhere can suppress this pupil's calculated
        # school default. Keep the sources of that default for this pupil.
        full_time = (
            person("is_full_time_student", year)
            | person("is_in_k12_school", year)
            | person("is_full_time_college_student", year)
        )
        older_pupil = (
            (full_time | person("is_pregnant", year))
            & person("is_citizen_or_legal_immigrant", year)
            & person("me_tanf_pupil_lives_with_relative", year)
        )
        minor = person("age_in_month", period) < age_limit.non_student
        return spm_unit.any(child & (minor | below_federal_limit | older_pupil))
