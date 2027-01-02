from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_asset_test import (
    exact_amount,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
)


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "SNAP excludes the resources of SSI and public assistance recipients "
        "and of nonhousehold members: excluded institution residents and "
        "ineligible students. Resources of members excluded solely for "
        "immigration status still count. "
        "A student's savings still count if the student could be exempt as "
        "a caregiver of a child under six on someone else's return or, "
        "studying full time without a spouse at home, as the only parent "
        "of a child under twelve. Parent IDs naming other members of the "
        "unit can rule out these exceptions. "
        "An annual snap_assets entry includes any excluded people's savings. "
        "If two student parents share the care of a child under six and the "
        "state lets only one of them claim the child, enter "
        "meets_snap_parent_exception as true for the parent who provides "
        "most of it and false for the other. In Arkansas, if neither does, "
        "the parent who pays most of the child's costs qualifies. "
        "Enter an account owned jointly with a "
        "student who can't get SNAP under the parent who can, because it "
        "counts in full. Name the child's parents with parent_1_id and "
        "parent_2_id."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        sources = parameters(period).gov.usda.snap.asset_test.sources
        year = period.this_year
        # Before 2015 the student test can't be calculated by default.
        # Use an entered determination even in those years.
        student = (
            person("is_snap_ineligible_student", period)
            if period.start.year >= 2015
            or has_input_for_period(
                person.simulation, "is_snap_ineligible_student", period
            )
            else np.zeros(person.count, dtype=bool)
        )
        # Use each person's own work or program answer first. For missing
        # answers, check their job, program, disability and age. TANF
        # recipients' savings stay out either way (7 CFR 273.8(e)(17)).
        answers = (
            ("meets_snap_non_parent_student_exception", period),
            ("meets_snap_work_exception", year),
            ("is_snap_employment_training_or_work_incentive_student", year),
            ("is_usda_disabled", year),
        )
        entered = [a for a in answers if has_input_for_period(person.simulation, *a)]
        missed = np.zeros(person.count, dtype=bool)
        if entered:
            # Not every benefit can be calculated before 2015. As before, the
            # savings of a student without an answer count in those years.
            exempt = np.ones(person.count, dtype=bool)
            if period.start.year >= 2015:
                p = parameters(period).gov.usda.snap.student
                hours = person("weekly_hours_worked_before_lsr", year)
                age = person("age_in_month", period)
                work = where(
                    reported(person, "meets_snap_work_exception", year),
                    person("meets_snap_work_exception", year),
                    (hours >= p.working_hours_threshold)
                    | person("is_federal_work_study_participant", year),
                )
                program_name = "is_snap_employment_training_or_work_incentive_student"
                program = where(
                    reported(person, program_name, year),
                    person(program_name, year),
                    person("is_snap_employment_training_student", year)
                    | person("is_snap_work_incentive_student", year),
                )
                programs = parameters(year).gov.usda.disabled_programs
                received = [add(person, year, [benefit]) > 0 for benefit in programs]
                usda_disabled = where(
                    reported(person, "is_usda_disabled", year),
                    person("is_usda_disabled", year),
                    np.logical_or.reduce(received),
                )
                exempt = (
                    work
                    | program
                    | person("is_disabled", year)
                    | usda_disabled
                    | p.age_threshold.calc(age).astype(bool)
                )
                missed = (
                    person("is_snap_higher_ed_student", year)
                    & exempt
                    & ~person("meets_snap_non_parent_student_exception", period)
                    & ~reported(
                        person, "meets_snap_non_parent_student_exception", period
                    )
                )
            for name, when in entered:
                student = student & (reported(person, name, when) | ~exempt)
        # Keep savings for a possible caregiver on someone else's return
        # (under six) or a possible sole parent studying full time without
        # a spouse at home (under twelve), unless parent links rule it out.
        if student.any():
            limits = parameters(period).gov.usda.snap.student.child_age_limit
            age = person("age_in_month", period)
            young = age < limits.two_parent
            older = ~young & (age < limits.single_parent)
            unit = spm_unit.members_entity_id
            first = person("co_resident_parent_1_index", year)
            second = person("co_resident_parent_2_index", year)
            first_here = (first >= 0) & (unit[first] == unit)
            second_here = (second >= 0) & (unit[second] == unit)
            neither_here = ~first_here & ~second_here

            def named_parent(index, linked):
                return np.bincount(index[linked], minlength=person.count) > 0

            has_own_child = person("own_children_in_household", year) > 0

            def possible_parent(children):
                youngest = person.spm_unit.min(where(children, age, np.inf))
                return (age >= youngest + PARENT_AGE_GAP) | (
                    has_own_child & np.isfinite(youngest)
                )

            # Under six, a blank ID still leaves room for another caregiver.
            named = named_parent(first, young & first_here) | named_parent(
                second, young & second_here
            )
            missing = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            filer = person("is_tax_unit_head_or_spouse", year)
            # A missed exemption can give the unit's only child care claim
            # to a parent who already qualifies without it.
            name = "meets_snap_parent_exception"
            answered = reported(person, name, period)
            formula_ran = not has_input_for_period(person.simulation, name, period)
            settled = filer & formula_ran & ~spm_unit.project(spm_unit.any(missed))
            caregiver = ~(answered | settled) & (
                named | possible_parent(young & (missing | neither_here))
            )

            # At six through eleven, any other parent in the unit rules out
            # sole parenthood, even when the second ID is blank.
            only = older & (~first_here | ~second_here | (first == second))
            parent = where(first_here, first, second)
            sole_parent = named_parent(parent, only & ~neither_here)
            single = (person.marital_unit.nb_persons() == 1) & (
                ~filer | (person.tax_unit.sum(filer) == 1)
            )
            single_parent = (
                person("is_full_time_college_student", year)
                & single
                & (sole_parent | possible_parent(older & neither_here))
            )
            student = student & (answered | ~(caregiver | single_parent))
        excluded = person("is_snap_resource_excluded_person", period) | student
        total = spm_unit("snap_assets", year)
        supplied = has_input_for_period(spm_unit.simulation, "snap_assets", year)
        if supplied:
            # Core fills missing rows with zero. An explicit zero still governs.
            entries = own_entries(spm_unit, "snap_assets", [year])
            if entries is not None:
                supplied = np.array([value is not None for (value,) in entries])
                total = where(supplied, total, add(spm_unit, year, sources))

        balances = max_(add(person, year, sources), 0)
        resources = total - spm_unit.sum(where(excluded, balances, 0))
        has_student = spm_unit.any(student)
        if has_student.any():
            # Subtracting a large student account from a rounded unit total
            # can erase the cent that puts a household over the limit.
            amounts = [exact_amount(person(source, year)) for source in sources]
            balances = max_(np.add.reduce(amounts), 0)
            included = spm_unit.sum(where(excluded, 0, balances))
            removed = spm_unit.sum(where(excluded, balances, 0))
            counted = where(supplied, exact_amount(total) - removed, included)
            resources = where(has_student, np.round(counted, 2), resources)
        # Subtracting stored 32-bit amounts can leave a fraction of a cent.
        counted = np.round(max_(resources, 0), 2)
        return where(spm_unit.all(excluded), 0, counted)
