from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    reported_caretaker,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.eligibility.me_tanf_pupil_lives_with_relative import (
    pupil_links,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        # me_tanf_is_dependent_child already tests attendance from 18 on. The
        # actual child age limits use the month of assistance.
        january_age = person("age_in_month", year.first_month)
        below_federal_limit = january_age < age_limit.federal_student
        full_time = person("is_full_time_student", year)
        age = person("age_in_month", period)
        minor = age < age_limit.non_student
        # Rule 124A II E(1) requires a child to live with a specified relative,
        # who may be outside the grant. A pregnant minor alone can still
        # qualify through me_tanf_pregnancy_due_date_eligible under E(2)(b).
        household = person.household
        alone = household.nb_persons() == 1
        # E(3)(b). Only two parent IDs that name people elsewhere show
        # that the older minor isn't the parent.
        first, second = co_resident_parent_indices(person, year)
        id_1, id_2 = person("parent_1_id", year), person("parent_2_id", year)
        complete = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
        absent = complete & (first < 0) & (second < 0)
        no_caretaker = (
            (household.nb_persons() == 2)
            & ~household.any(~minor)
            & household.any(absent & (age < household.max(age)))
            & ~household.any(reported_caretaker(person, year))
        )
        caretaker = ~alone & ~no_caretaker
        pupil = child & ~minor
        chart = period.start.date >= date(2019, 10, 1)
        # Rule 118A II F(1) allows a child receiving SSI to qualify a
        # caretaker. Test immigration eligibility separately from membership.
        eligible_status = person("me_tanf_immigration_eligible_person", period)
        eligible_child = child & minor & caretaker & (eligible_status | (not chart))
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
        # A blank that reads false meets either test, because it can also make
        # the pupil a spouse on the parent's return.
        residence = where(full_time, residence, earlier | residence)
        # Below 19, retain the school route for unresolved relationships.
        residence = where(below_federal_limit, possible, residence)
        return spm_unit.any(eligible_child | (pupil & residence & status))
