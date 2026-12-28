from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def entered_tea_membership(person, period):
    # Core fills missing boolean entries with False. In a situation, check
    # each person's own entry before applying the stored answer. Direct
    # array inputs supply one answer for every person.
    situation = getattr(person.simulation, "situation_input", None) or {}
    people = situation.get("people", {})
    if not people:
        return np.ones(person.count, dtype=bool)
    month = str(period)
    year = str(period.this_year)

    def entered(row):
        value = row.get("ar_tea_unit_member")
        if isinstance(value, dict):
            return value.get(month) is not None or value.get(year) is not None
        return value is not None

    return np.array([entered(people.get(key, {})) for key in person.ids])


class meets_snap_non_parent_student_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets a SNAP student exception other than the parent exceptions"
    documentation = (
        "Keep the calculated TANF share unless the entries rule out the "
        "student as a parent and identify another parent outside the couple. "
        "Use own_children_in_household or parent ids to identify parents. The "
        "estimate can miss a grown child a state keeps in the assistance "
        "unit or an adult relative receiving aid for a child. Enter the "
        "student's annual tanf_person amount to specify receipt, or "
        "ar_tea_unit_member for monthly Arkansas family membership. "
        "In Missouri, use the calculated assistance case and months with a "
        "grant. Enter parent_1_id and parent_2_id to identify both parents. "
        "An annual family payment does not identify the months paid."
    )
    definition_period = MONTH
    defined_for = "is_snap_higher_ed_student"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#e",
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(b)",
        "https://dssmanuals.mo.gov/food-stamps/1135-000-00/1135-025-00/",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(c)(2)",
        "https://www.ecfr.gov/current/title-45/section-233.20#p-233.20(a)(3)(viii)",
    )

    def formula(person, period, parameters):
        # Exception 1: Under 18 or age 50 or older, in the month: the same age
        # that decides the other SNAP age rules, the monthly age if one was
        # entered and the yearly age otherwise.
        year = period.this_year
        age = person("age_in_month", period)
        p = parameters(period).gov.usda.snap.student
        # Cast to bool: single_amount bool brackets return int (0/1), which
        # would make a later ~ a bitwise negation instead of a logical one.
        meets_age_exception = p.age_threshold.calc(age).astype(bool)

        # Exception 2: Not physically or mentally fit (disabled). 7 CFR
        # 273.24(c)(2)(i) treats receipt of disability benefits as
        # establishing unfitness for employment, applied here by analogy,
        # so the USDA receipt-based definition also qualifies.
        meets_disability_exception = person("is_disabled", year) | person(
            "is_usda_disabled", year
        )

        # Exceptions 3 and 7: Placed in or enrolled in an institution of
        # higher education through a qualifying program — an employment and
        # training program (Exception 3: WIOA, SNAP E&T career/technical or
        # remedial coursework, the Trade Act, or a state or local program) or
        # a title IV work incentive / JOBS / TANF work program (Exception 7).
        meets_program_placement_exception = person(
            "is_snap_employment_training_or_work_incentive_student", year
        )

        # Exception 4: Employed at least 20 hours per week or work-study
        meets_work_hours_exception = person("meets_snap_work_exception", year)

        # Exception 6: Receiving TANF benefits (part A of title IV). A CalWORKs
        # family whose grant is withheld under $10 is "a recipient of aid for
        # all other purposes" (45 CFR 233.20(a)(3)(viii)(D)). An entered
        # zero rules out a paid share, but not withheld aid or reported receipt.
        paid = person("tanf_person", year) > 0
        entered = has_input_for_period(person.simulation, "tanf_person", year)
        withheld = person.spm_unit("ca_calworks_receives_aid_with_take_up", year) & (
            person.spm_unit("tanf", year) == 0
        )
        receives_tanf = paid
        if not entered or np.any(withheld):
            limits = parameters(year).gov.hhs.tanf.cash.eligibility.age_limit
            child = age < where(
                person("is_in_secondary_school", year),
                limits.student,
                limits.non_student,
            )
            # 20 CAR 502-909(a) keeps the child through the birthday month.
            in_ar = person.household("state_code_str", period) == "AR"
            child = child | (
                in_ar
                & (age == limits.non_student)
                & (person("age_in_month", period.last_month) < limits.non_student)
            )
            dependent = child & person("is_tax_unit_dependent", year)
            heads_family = person(
                "is_tax_unit_head_or_spouse", year
            ) & person.tax_unit.any(dependent)
            # An is_parent input elsewhere can suppress its formula here.
            parent = (
                person("is_parent", year)
                | (person("own_children_in_household", year) > 0)
                | (linked_child_count(person, year) > 0)
                | heads_family
            )
            other_parent = person.spm_unit.sum(parent) > person.marital_unit.sum(parent)

            # Model assumption: a parent is at least 12 years older than
            # their child. A missing parent id leaves that possibility open.
            missing_id = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            youngest = person.spm_unit.min(where(child & missing_id, age, np.inf))
            could_be_parent = age >= youngest + 12
            excluded = (
                ~person.marital_unit.any(parent)
                & other_parent
                & ~child
                & ~person("is_pregnant", year)
                & ~could_be_parent
            )
            if has_input_for_period(person.simulation, "ar_tea_unit_member", period):
                excluded = where(
                    in_ar & entered_tea_membership(person, period),
                    ~person("ar_tea_unit_member", period),
                    excluded,
                )
            in_mo = person.household("state_code_str", period) == "MO"
            if not entered and in_mo.any():
                in_case = person("mo_tanf_is_assistance_unit_member", period) & person(
                    "mo_tanf_immigration_status_eligible", period
                )
                mo_child = person("mo_tanf_dependent_child", period)
                first, second = co_resident_parent_indices(person, year)
                # Keep the age proxy only when no parent resolves at home
                # and a blank slot could still name the student.
                open_child = mo_child & (first < 0) & (second < 0) & missing_id
                youngest_open = person.spm_unit.min(where(open_child, age, np.inf))
                named = linked_child_count(person, year, mo_child) > 0
                not_a_parent = (
                    ~person.marital_unit.any(parent)
                    & other_parent
                    & (age < youngest_open + 12)
                )
                excluded = where(in_mo, ~in_case & (not_a_parent | named), excluded)
                if not _payment_decides(
                    person.spm_unit.reference_entity,
                    year,
                    {"tanf", "tanf_if_takes_up"},
                    parameters,
                ):
                    paid = paid & (~in_mo | (person.spm_unit("mo_tanf", period) > 0))
            receives_tanf = (paid | withheld) & ~excluded
            if entered:
                receives_tanf = paid | receives_tanf
        reported_tanf = add(person.spm_unit, year, ["receives_tanf"]) > 0

        return (
            meets_age_exception
            | meets_disability_exception
            | meets_program_placement_exception
            | meets_work_hours_exception
            | receives_tanf
            | reported_tanf
        )
