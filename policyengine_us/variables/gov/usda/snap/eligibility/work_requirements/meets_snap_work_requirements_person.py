from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements._exempt_from_tanf_work_rule import (
    exempt_from_tanf_work_rule_by_age,
)
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.meets_snap_abawd_work_requirements import (
    calculated_abawd_work_requirements,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


def follows_tanf_work_rule(person, period, parameters):
    """Whether a parent is taken to comply with the TANF work rule.

    42 U.S.C. 607(e)(1) makes a State cut or end the cash aid of a family if a
    member refuses to work without good cause. So a parent in a family with a
    grant counts as complying unless is_tanf_work_requirement_noncompliant is
    entered. A false is_complying_with_tanf_work_requirements doesn't say so,
    because that is also the value of a blank answer. The recipient status is
    yearly, so it counts in every month.
    """
    year = period.this_year
    # The TANF age limits start in July 2010.
    limits = parameters(
        max(period.start, instant("2010-07-01"))
    ).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age_in_month", period)
    child = age < where(
        person("is_in_secondary_school", year), limits.student, limits.non_student
    )
    # The head and spouse of a return with a child count as the child's parents.
    claims_child = person("is_tax_unit_head_or_spouse", year) & person.tax_unit.any(
        child & person("is_tax_unit_dependent", year)
    )
    parent = claims_child | is_parent_of_child_in_spm_unit(person, year, child)
    # 20 CAR 502-524(c) exempts a caretaker who opts out of the TEA unit.
    in_ar = person.household("state_code_str", period) == "AR"
    return (
        person.spm_unit("is_tanf_recipient_paid_or_withheld", year)
        & (~in_ar | person("ar_tea_unit_member", period))
        & person.marital_unit.any(parent)
        & ~person("is_tanf_work_requirement_noncompliant", period)
    )


class meets_snap_work_requirements_person(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for SNAP benefits via work requirements"
    definition_period = MONTH
    reference = (
        "https://www.fns.usda.gov/snap/work-requirements",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)(iii)",
        # 20 CAR 502-524(c).
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(f)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(b)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(c)(4)",
        "https://www.law.cornell.edu/uscode/text/7/2015#d_2",
        "https://www.law.cornell.edu/uscode/text/42/607#e",
    )

    def formula(person, period, parameters):
        general_work_requirements = person(
            "meets_snap_general_work_requirements", period
        )
        abawd_work_requirements = person("meets_snap_abawd_work_requirements", period)
        # The household-child ABAWD gate (7 CFR 273.24(c)(4); post-HR1
        # threshold from 7 U.S.C. 2015(o)(3)(C)) lives in
        # has_snap_abawd_household_child: a person residing with any
        # household member under the dependent-age threshold is routed
        # around the ABAWD time limit.
        has_household_child = person("has_snap_abawd_household_child", period)
        # 7 U.S.C. 2015(d)(2)(A) and (o)(3)(D): the time limit doesn't apply to
        # a person who complies with the TANF work rule. This stands here and
        # not in is_snap_abawd_exempt, because Medicaid's community engagement
        # rule passes people through whom SNAP's work rules cover. A parent who
        # complies with the TANF rule passes through too.
        follows_tanf_rule = follows_tanf_work_rule(person, period, parameters)
        # A state that exempts an older recipient from its TANF work rule
        # leaves nobody of that age "subject to" it.
        follows_tanf_rule = follows_tanf_rule & ~exempt_from_tanf_work_rule_by_age(
            person, period, parameters
        )
        # An entered result of the time limit stands for the person who has it.
        time_limit = "meets_snap_abawd_work_requirements"
        if has_input_for_period(person.simulation, time_limit, period):
            entered = entered_by_person(person, time_limit, period)
            follows_tanf_rule = follows_tanf_rule & ~entered
            # Core stores false for everybody whose answer is blank.
            abawd_work_requirements = where(
                entered,
                abawd_work_requirements,
                calculated_abawd_work_requirements(person, period, parameters),
            )
        return where(
            has_household_child,
            general_work_requirements,
            (abawd_work_requirements | follows_tanf_rule) & general_work_requirements,
        )
