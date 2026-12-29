from policyengine_us.model_api import *


class meets_snap_non_parent_student_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets a SNAP student exception other than the parent exceptions"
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

        # Exception 6: Receiving TANF benefits (part A of title IV). A CalWORKs
        # family whose grant is withheld under $10 is "a recipient of aid for
        # all other purposes" (45 CFR 233.20(a)(3)(viii)(D)).
        tanf = person("tanf_person", year)
        receipt = ["receives_tanf", "ca_calworks_receives_aid_with_take_up"]
        receives_tanf = (tanf > 0) | (add(person.spm_unit, year, receipt) > 0)
        # 7 CFR 273.2(j) counts grants withheld below the minimum.
        receives_tanf |= person.spm_unit("tanf_grant_withheld", period)
        # Arizona's R6-12-705(C) says the same of its withheld grants. They cover the
        # parent or caretaker, unless only a child applied, but no grown child.
        filer = person("is_tax_unit_head_or_spouse", year)
        with_child = person.tax_unit.any(person("az_tanf_dependent_child", period))
        receives_tanf = receives_tanf | (
            person.spm_unit("az_tanf_withheld_aid", year)
            & ~person.spm_unit("az_tanf_child_only_application", period)
            & (person("is_parent", year) | (filer & with_child))
        )

        return (
            meets_age_exception
            | meets_disability_exception
            | meets_program_placement_exception
            | meets_work_hours_exception
            | receives_tanf
        )
