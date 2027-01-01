from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def household_entries(person):
    """The entries of a household calculation, or nothing for a dataset."""
    simulation = person.simulation
    # A household read from a YAML file keeps its entries under another name.
    return (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )


def typed_by_person(person, name, period):
    """Whether each person in the household's entries has one for the period."""
    simulation = person.simulation
    # An entry without a period is for the default period.
    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    month = str(period)
    year = str(period.this_year)

    def entered(row):
        value = row.get(name)
        if not isinstance(value, dict):
            value = {default: value}
        # The periods can be entered as text or as numbers.
        stored = {str(when): answer for when, answer in value.items()}
        return stored.get(month) is not None or stored.get(year) is not None

    return [
        entered(row) for row in household_entries(person).get("people", {}).values()
    ]


def entered_by_person(person, name, period):
    # Core fills omitted amounts and flags with zero. In a situation, check
    # each person's own entry before applying the stored answer. Direct
    # array inputs supply one answer for every person.
    # A chart repeats the home and adds the copy's number to each name, so go by
    # the order of the people instead of their names.
    answers = typed_by_person(person, name, period)
    if not any(answers):
        # A direct input array has no corresponding situation entries.
        return np.full(
            person.count, has_input_for_period(person.simulation, name, period)
        )
    return np.tile(answers, person.count // len(answers))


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
        "student's annual tanf_person amount to specify receipt. Zero rules "
        "out a paid share, while omission uses the family grant divided by "
        "family size and checks membership. Neither rules out withheld aid. Use "
        "ar_tea_unit_member for monthly Arkansas family membership. "
        "In Missouri, use the calculated assistance case and months with a "
        "grant. Enter parent_1_id and parent_2_id to identify both parents. "
        "An annual family payment does not identify the months paid. "
        "For SNAP under 7 USC 2015(e)(6) and 7 CFR 273.5(b)(3), count the "
        "18th birthday month when successive monthly ages show the change. "
        "Arkansas TEA retains the child under 20 CAR 502-909(a) (October "
        "2024 manual). From January 2024, use Vermont Reach Up Rule "
        "2221(b)-(c) for a child living with a caretaker. "
        "In 2026 a missing share can restore $3,000 for a California "
        "student parent and child. A Vermont family of three can gain "
        "$246 in December when the student turns 18."
    )
    definition_period = MONTH
    defined_for = "is_snap_higher_ed_student"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2015/#e",
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(b)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(c)(2)",
        "https://www.ecfr.gov/current/title-45/section-233.20#p-233.20(a)(3)(viii)",
    )

    def formula(person, period, parameters):
        # Exception 1: Under 18 or age 50 or older, in the month: the same age
        # that decides the other SNAP age rules, the monthly age if one was
        # entered and the yearly age otherwise. Withheld TANF also uses the month.
        # Other inputs use the year, as before.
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

        # Exception 6: Receiving TANF benefits (part A of title IV). A CalWORKs or ADC
        # family whose grant is withheld under $10 is "a recipient of aid for
        # all other purposes" (45 CFR 233.20(a)(3)(viii)(D)), and 7 CFR 273.2(j)
        # counts grants withheld below the minimum. An entered zero rules out
        # a paid share, but not withheld aid or reported receipt.
        entered = entered_by_person(person, "tanf_person", year)
        paid = person("tanf_person", year) > 0
        withheld = (
            person.spm_unit("ca_calworks_receives_aid_with_take_up", year)
            & (person.spm_unit("tanf", year) == 0)
        ) | person.spm_unit("tanf_grant_withheld", period)
        # Nebraska withholds ADC grants under $10. They cover only the ADC unit.
        withheld = withheld | (
            person.spm_unit("ne_adc_has_unissued_grant", period)
            & person("ne_adc_unit_member", period)
        )
        # K.A.R. 30-4-140(a)(2) continues recipient status in Kansas, for the
        # people in the month's assistance unit.
        withheld = withheld | (
            person.spm_unit("ks_tanf_payment_withheld", period)
            & person("ks_tanf_is_monthly_assistance_unit_member", period)
        )
        receives_tanf = paid
        if np.any(~entered | withheld):
            share = person.spm_unit("tanf", year) / person.spm_unit.nb_persons()
            paid = where(entered, paid, share > 0)
            limits = parameters(year).gov.hhs.tanf.cash.eligibility.age_limit
            child = age < where(
                person("is_in_secondary_school", year),
                limits.student,
                limits.non_student,
            )
            # 20 CAR 502-909(a) keeps the child through the birthday month.
            in_ar = person.household("state_code_str", period) == "AR"
            birthday = (np.floor(age) == limits.non_student) & (
                np.floor(person("age_in_month", period.last_month)) < limits.non_student
            )
            child = child | (in_ar & birthday)
            # Georgia TANF §§ 1305 and 1347 include full-time college students at 18.
            child = child | person("ga_tanf_child_age_eligible", period)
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

            # A missing parent id leaves open the possibility of parenthood.
            missing_id = (person("parent_1_id", year) == 0) | (
                person("parent_2_id", year) == 0
            )
            youngest = person.spm_unit.min(where(child & missing_id, age, np.inf))
            work = parameters(period).gov.usda.snap.work_requirements
            could_be_parent = age >= youngest + work.parent_child_age_difference
            excluded = (
                ~person.marital_unit.any(parent)
                & other_parent
                & ~child
                & ~person("is_pregnant", year)
                & ~could_be_parent
            )
            if has_input_for_period(person.simulation, "ar_tea_unit_member", period):
                excluded = where(
                    in_ar & entered_by_person(person, "ar_tea_unit_member", period),
                    ~person("ar_tea_unit_member", period),
                    excluded,
                )
            in_mo = person.household("state_code_str", period) == "MO"
            if (in_mo & ~entered).any():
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
                    & (age < youngest_open + work.parent_child_age_difference)
                )
                excluded = where(
                    in_mo & ~entered, ~in_case & (not_a_parent | named), excluded
                )
                if not _payment_decides(
                    person.spm_unit.reference_entity,
                    year,
                    {"tanf", "tanf_if_takes_up"},
                    parameters,
                ):
                    paid = paid & (
                        entered | ~in_mo | (person.spm_unit("mo_tanf", period) > 0)
                    )
            paid_member = entered | ~excluded
            # Use the dated Reach Up determination for paid aid only.
            if period.start.year >= 2024:
                vt_birthday = birthday & (
                    person.household("state_code_str", period) == "VT"
                )
                if vt_birthday.any():
                    paid_member = paid_member | (
                        vt_birthday & person("vt_reach_up_dependent_child", period)
                    )
            receives_tanf = (paid & paid_member) | (withheld & ~excluded)
        # 7 CFR 273.5(b)(3) requires the student to receive aid. A calculated
        # per-capita share of a child's Arizona grant does not establish receipt.
        filer = person("is_tax_unit_head_or_spouse", year)
        with_child = person.tax_unit.any(person("az_tanf_dependent_child", period))
        in_az = person.household("state_code", period) == StateCode.AZ
        if in_az.any():
            child_only = in_az & person.spm_unit(
                "az_tanf_child_only_application", period
            )
            # An amount entered for the person stands, whether paid or zero.
            modeled = in_az & ~entered & (person.spm_unit("tanf", year) > 0)
            if child_only.any() and not _payment_decides(
                person.spm_unit.reference_entity,
                year,
                {"tanf", "tanf_if_takes_up"},
                parameters,
            ):
                outside = child_only & ~person(
                    "az_tanf_child_only_payment_member", period
                )
                receives_tanf = receives_tanf & ~(modeled & outside)
        # Arizona's R6-12-705(C) says the same of its withheld grants. They cover the
        # parent or caretaker, unless only a child applied, but no grown child.
        receives_tanf = receives_tanf | (
            person.spm_unit("az_tanf_withheld_aid", year)
            & ~person.spm_unit("az_tanf_child_only_application", period)
            & (person("is_parent", year) | (filer & with_child))
        )
        reported_tanf = add(person.spm_unit, year, ["receives_tanf"]) > 0

        return (
            meets_age_exception
            | meets_disability_exception
            | meets_program_placement_exception
            | meets_work_hours_exception
            | receives_tanf
            | reported_tanf
        )
