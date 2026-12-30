from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_asset_test import (
    exact_amount,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)


def _two_counted_parents(person, year, gap):
    """Adults who each report the household's only child as their own."""
    household = person.household
    age = person("age", year)
    count = person("own_children_in_household", year)
    minor = age < 18
    counted = count > 0
    has_ids = (person("parent_1_id", year) != 0) | (person("parent_2_id", year) != 0)
    pair = counted & (count == 1) & ~minor
    youngest = household.min(where(pair, age, np.inf))
    oldest = household.max(where(pair, age, -np.inf))
    child_age = household.max(where(minor, age, -np.inf))
    stranger = ~pair & ~minor
    settled = (
        ~household.any(has_ids)
        & (household.nb_persons() == person.spm_unit.nb_persons())
        & (household.sum(minor) == 1)
        & (household.sum(counted) == 2)
        & (household.sum(pair) == 2)
        & (youngest >= child_age + gap)
        & (oldest < youngest + gap)
        & ~household.any(stranger & (age + gap <= oldest))
    )
    return pair & settled


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "SNAP excludes the resources of SSI and public assistance recipients "
        "and of ineligible students, who are nonhousehold members. Resources "
        "of members excluded solely for immigration status still count. "
        "A student's savings still count if the student could be exempt as "
        "a caregiver of a child under six on someone else's return or, "
        "studying full time without a spouse at home, as the only parent "
        "of a child under twelve. Parent IDs naming other members of the "
        "unit can rule out these exceptions. Counts of own children can "
        "also rule out the single-parent exception when two adults of "
        "similar age each report the household's only child as their own. "
        "An annual snap_assets entry includes any excluded people's savings."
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
        student = person("is_snap_ineligible_student", period)
        # Keep savings for a possible caregiver on someone else's return
        # (under six) or a possible sole parent studying full time without
        # a spouse at home (under twelve), unless parent links rule it out.
        if student.any():
            snap = parameters(period).gov.usda.snap
            age = person("age_in_month", period)
            limits = snap.student.child_age_limit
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

            def possible_parent(children):
                youngest = person.spm_unit.min(where(children, age, np.inf))
                gap = snap.work_requirements.parent_child_age_difference
                return age >= youngest + gap

            # Under six, a blank ID still leaves room for another caregiver.
            named = named_parent(first, young & first_here) | named_parent(
                second, young & second_here
            )
            missing = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            filer = person("is_tax_unit_head_or_spouse", year)
            caregiver = ~filer & (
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
            gap = snap.work_requirements.parent_child_age_difference
            single_parent = single_parent & ~_two_counted_parents(person, year, gap)
            student = student & ~(caregiver | single_parent)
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
        return where(spm_unit.all(excluded), 0, max_(resources, 0))
