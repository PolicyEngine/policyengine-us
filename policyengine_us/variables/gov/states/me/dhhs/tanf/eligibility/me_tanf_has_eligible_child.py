from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.eligibility.me_tanf_pupil_lives_with_relative import (
    pupil_links,
)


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
        # From 19 on, a pupil needs full-time attendance.
        # For a pregnant pupil the school entry alone counts, because without an entry
        # of full-time attendance the model can't tell.
        attendance = (
            below_federal_limit
            | person("is_full_time_student", year)
            | person("is_pregnant", year)
        )
        child = age < age_limit.non_student
        pupil = secondary_student & attendance & ~child & (age < age_limit.student)
        chart = period.start.date >= date(2019, 10, 1)
        # Rule 118A II F(1) allows a child receiving SSI to qualify a
        # caretaker. Test immigration eligibility separately from membership.
        eligible_status = person("me_tanf_immigration_eligible_person", period)
        eligible_child = child & (eligible_status | (not chart))
        if not np.any(pupil):
            return spm_unit.any(eligible_child)

        residence = person("me_tanf_pupil_lives_with_relative", year)
        status = where(
            below_federal_limit,
            eligible_status | (not chart),
            person("is_citizen_or_legal_immigrant", year),
        )
        # Before the first child-only chart, keep the earlier payment proxy.
        if not chart or np.any(
            pupil & (below_federal_limit | (person.spm_unit.nb_persons() > 2))
        ):
            earlier = np.zeros(person.count, dtype=bool)
            unresolved = np.zeros(person.count, dtype=bool)
            possible = np.zeros(person.count, dtype=bool)
            home = person.household.reference_entity.members_entity_id
            tax = person.tax_unit.reference_entity.members_entity_id
            couple = person.marital_unit.reference_entity.members_entity_id
            filer = person("is_tax_unit_head_or_spouse", year)
            related = person("is_related_to_head_or_spouse", year)
            member = person("me_tanf_is_assistance_unit_member", period)
            for row, relative, previous in pupil_links(person, year):
                earlier |= previous
                other = (
                    (row >= 0) & (row != np.arange(person.count)) & (home == home[row])
                )
                same_return = tax == tax[row]
                spouse = (couple == couple[row]) | (same_return & filer & filer[row])
                unrelated = same_return & (~related | ~related[row])
                possible |= other & ~spouse & (relative | ~unrelated)
                # A separate adult may be a roommate. Do not start a grant
                # that pays them until their exclusion or relationship is known.
                unresolved |= (
                    other
                    & ~relative
                    & member[row]
                    & ~child[row]
                    & (~same_return | unrelated)
                )
            residence = where(unresolved | (not chart), earlier, residence)
            # Below 19, retain the school route for unresolved relationships.
            residence = where(below_federal_limit, possible, residence)
        return spm_unit.any(eligible_child | (pupil & residence & status))
