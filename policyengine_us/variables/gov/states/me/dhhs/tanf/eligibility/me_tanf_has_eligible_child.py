from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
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
        child = person("me_tanf_is_dependent_child", period)
        age_limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        # Keep the school-only presumption through the year a pupil turns
        # 19. The actual child age limits use the month of assistance.
        january_age = person("age_in_month", year.first_month)
        below_federal_limit = january_age < age_limit.federal_student
        # From 19 on, a pupil needs full-time attendance. A blank counts as full
        # time, though another person's answer then stores false for it. For a
        # pregnant pupil the school entry alone counts.
        full_time = person("is_full_time_student", year)
        blank = ~reported(person, "is_full_time_student", year)
        attendance = (
            below_federal_limit | full_time | blank | person("is_pregnant", year)
        )
        age = person("age_in_month", period)
        minor = age < age_limit.non_student
        pupil = child & ~minor & attendance
        chart = period.start.date >= date(2019, 10, 1)
        # Rule 118A II F(1) allows a child receiving SSI to qualify a
        # caretaker. Test immigration eligibility separately from membership.
        eligible_status = person("me_tanf_immigration_eligible_person", period)
        eligible_child = child & minor & (eligible_status | (not chart))
        if not np.any(pupil):
            return spm_unit.any(eligible_child)

        residence = person("me_tanf_pupil_lives_with_relative", year)
        # State funds from the 19th birthday on need a federal status.
        status = where(
            age < age_limit.federal_student,
            eligible_status | (not chart),
            person("is_citizen_or_legal_immigrant", year),
        )
        # Before the first child-only chart, keep the earlier payment proxy.
        earlier = np.zeros(person.count, dtype=bool)
        unresolved = np.zeros(person.count, dtype=bool)
        possible = np.zeros(person.count, dtype=bool)
        home = person.household.reference_entity.members_entity_id
        tax = person.tax_unit.reference_entity.members_entity_id
        related = person("is_related_to_head_or_spouse", year)
        member = person("me_tanf_is_assistance_unit_member", period)
        couple = person.marital_unit.reference_entity.members_entity_id
        guessed = person.marital_unit("is_couple_inferred_from_ages", year)
        for row, relative, previous, spouse in pupil_links(person, year):
            earlier |= previous
            other = (row >= 0) & (row != np.arange(person.count)) & (home == home[row])
            same_return = tax == tax[row]
            unrelated = same_return & (~related | ~related[row])
            # Below 19 only a known marriage rules somebody out. The yearly age and
            # another family's attendance answer can make a parent a tax spouse.
            married = (couple == couple[row]) & ~guessed
            possible |= other & (relative | (~married & ~unrelated))
            # A separate adult may be a roommate. Do not start a grant
            # that pays them until their exclusion or relationship is known.
            unresolved |= (
                other
                & ~spouse
                & ~relative
                & member[row]
                & ~minor[row]
                & (~same_return | unrelated)
            )
        residence = where(unresolved | (not chart), earlier, residence)
        # When pregnancy substitutes for full-time attendance, retain the
        # earlier test. A blank that reads false meets either test, because it
        # can also make the pupil a spouse on the parent's return.
        residence = where(full_time, residence, earlier | (blank & residence))
        # Below 19, retain the school route for unresolved relationships.
        residence = where(below_federal_limit, possible, residence)
        return spm_unit.any(eligible_child | (pupil & residence & status))
