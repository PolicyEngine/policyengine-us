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
        age = person("age_in_month", period)
        secondary_student = person("is_in_secondary_school", year)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        # Below 19 in the yearly age, the school entry alone counts, because
        # is_full_time_student without an entry covers only ages 5 to 17.
        below_federal_limit = person("age", year) < age_limit.federal_student
        # From 19 on, a pupil needs full-time attendance and a relative in the
        # unit: the filer whose dependent the pupil is, or somebody entered as a
        # parent.
        # NOTE: The model has no child-only amount for a pupil whose relatives are
        # all ineligible noncitizens, so that pupil doesn't count.
        eligible_status = person("is_citizen_or_legal_immigrant", year)
        filer = person("is_tax_unit_head_or_spouse", year)
        related = person("is_related_to_head_or_spouse", year)
        filer_in_unit = spm_unit.project(spm_unit.any(filer & eligible_status))
        is_parent = person("is_parent", year)
        parent_in_unit = spm_unit.project(spm_unit.any(is_parent & eligible_status))
        has_relative = (~filer & related & filer_in_unit) | parent_in_unit
        older_pupil = (
            person("is_full_time_student", year) & eligible_status & has_relative
        )
        limit = where(
            secondary_student & (below_federal_limit | older_pupil),
            age_limit.student,
            age_limit.non_student,
        )
        return spm_unit.any(age < limit)
