from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def own_college_status(person, year):
    """Each person's own latest entry of full-time college through this year.

    An entry holds for later years too. But another family's entry for a later
    year leaves false there for everybody without one. A true always counts,
    also if a program wrote it after the household's entries.
    """
    name = "is_full_time_college_student"
    status = person(name, year)
    simulation = person.simulation
    holder = simulation.get_holder(name)
    entered = holder.get_input_periods(simulation.branch_name)
    for entry in sorted(entered, key=lambda entry: entry.start):
        if entry.start <= year.start:
            value = person(name, entry)
            status = where(reported(person, name, entry) | value, value, status)
    return status


def own_training(person, period):
    """Whether the student's own entry shows equivalent training in this month.

    Beside a family that enters the whole year, Core carries another student's
    last monthly entry into later months. And in the months of such an entry it
    puts false over the yearly entries of the others. So where a household was
    built from entries, only a month with an own entry counts, and a yearly true
    holds over a stored false.
    """
    name = "mt_tanf_full_time_equivalent_training"
    stored = person(name, period)
    own = entered_values(person, name, period)
    if own is None:
        return stored
    by_year = entered_values(person, name, period.this_year)
    return np.array(own, dtype=bool) & (stored | np.array(by_year, dtype=bool))


class mt_tanf_full_time_equivalent_training(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Full-time equivalent training for Montana TANF"
    documentation = (
        "Enter true for each month of full-time training equivalent to high "
        "school, and false for each month without it. The yearly entries decide "
        "only for months without an entry. ATTENDING describes school "
        "only. With is_in_secondary_school true and is_in_k12_school entered "
        "as false, an explicit true for is_full_time_student also establishes "
        "training alongside part-time school, unless "
        "is_full_time_college_student is true. An inferred true does not, and "
        "neither does an explicit one if is_in_k12_school is blank. Training alone "
        "does not exclude wages because that requires school attendance."
        " In 2026 a qualifying parent and 18-year-old with $75 monthly "
        "countable income receive $6,000 for twelve eligible months."
    )
    reference = "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        # A confirmation applies only to the entered month.
        return person.filled_array(False)


class mt_tanf_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for Montana TANF based on demographics"
    reference = "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf.age_threshold
        year = period.this_year
        age = person("age_in_month", period)
        # Prefer the student's own parent links, even across tax returns.
        unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        parent_in_unit = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        # Without links, an older related filer can stand in for a caretaker.
        # A spouse alone does not establish a caretaker relationship.
        related = person("is_related_to_head_or_spouse", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        caretaker_age = person.spm_unit.max(where(head_or_spouse & related, age, 0))
        is_parent = person("is_parent", year)
        tax_dependent = person("is_tax_unit_dependent", year)
        has_caretaker = where(
            has_parent_ids(person, year),
            parent_in_unit,
            (age < caretaker_age)
            & related
            & (person.marital_unit.nb_persons() != 2)
            & (~is_parent | tax_dependent),
        )
        separate_filer = has_caretaker & (person.tax_unit.nb_persons() == 1)
        # A minor parent can default to a tax dependent because only adults
        # are inferred as tax heads, even when the parent lives alone with a child.
        independent_parent = is_parent & ~has_caretaker
        dependent = separate_filer | (tax_dependent & ~independent_parent)

        attendance = person("mt_tanf_school_attendance", period)
        status = attendance.possible_values
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        # A later array answers for every row, including false values that
        # look just like the padding beside an original household entry.
        k12 = "is_in_k12_school"
        in_k12 = person(k12, year)
        simulation = person.simulation
        writes = getattr(simulation.get_holder(k12), "_ltss_set_inputs", ())
        if (simulation.branch_name, year) in writes:
            k12_entered = person.filled_array(True)
        else:
            k12_entered = reported(person, k12, year)
        # Assume school from 5 to 17 only for blanks, unless all months
        # explicitly show no school.
        if not k12_entered.all():
            years_old = person("age", year)
            no_school = person.filled_array(True)
            for month in year.get_subperiods(MONTH):
                no_school &= person("mt_tanf_school_attendance", month) == status.NONE
            assumed = (years_old >= 5) & (years_old <= 17) & ~no_school
            in_k12 = where(k12_entered, in_k12, assumed)
        # Secondary enrollment can impute full-time study. In a supplied
        # array, only pupils explicitly marked true have a true value.
        # Full-time college study is not training equivalent to high school.
        # Beside recorded part-time school, full-time study can be anything.
        # It is training only if the student's own K-12 entry is false.
        supplied = (
            has_input_for_period(person.simulation, "is_full_time_student", year)
            & k12_entered
            & ~own_college_status(person, year)
        )
        training = "mt_tanf_full_time_equivalent_training"
        confirmed = own_training(person, period)
        # A false rules training out. But with K-12 and attendance blank, the
        # yearly entries still show full-time high school.
        ruled_out = reported(person, training, period) & (
            k12_entered | (attendance != status.USE_ANNUAL)
        )
        full_time_training = confirmed | (
            full_time_secondary
            & ~in_k12
            & ~ruled_out
            & ((attendance != status.ATTENDING) | supplied)
        )
        full_time_school = where(
            attendance == status.USE_ANNUAL,
            full_time_secondary & in_k12,
            attendance == status.FULL_TIME_HIGH_SCHOOL,
        )
        age_limit = where(
            full_time_school | full_time_training, p.student_dependent, p.minor_child
        )

        return dependent & (age < age_limit)
