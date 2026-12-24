from policyengine_us.model_api import *


class dependent_kiddie_tax_applies(Variable):
    value_type = bool
    entity = Person
    label = "Federal Kiddie Tax applies to dependent"
    documentation = (
        "Whether IRC 1(g) (Form 8615, Tax for Certain Children Who Have "
        "Unearned Income) applies to a tax unit dependent: the child is under "
        "18 at year end, or is age 18 (or 19-23 and a full-time student) with "
        "earned income not exceeding half of their support "
        "(care_and_support_costs, or estimated_care_and_support_costs when "
        "nobody reports support), and has unearned income exceeding twice "
        "the IRC 63(c)(5)(A) dependent standard deduction floor. The model "
        "doesn't know whether capital helps produce a business's income. IRC "
        "911(d)(2)(B) counts at most 30% of such a business's net profits as "
        "earned income; the model counts all of them, as for a business built "
        "on services alone."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1/#g-2",
        "https://uscode.house.gov/us/usc/t26/s1/#g-4",
        "https://uscode.house.gov/us/usc/t26/s911/#d-2",
        "https://www.irs.gov/pub/irs-prior/i8615--2025.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs
        age = person("age", period)
        is_student = person("is_full_time_student", period)
        age_limit = p.dependent.ineligible_age
        support_test = p.income.amt.exemption.child.support_test

        # IRC 1(g)(2)(A)(i): under 18 at the close of the taxable year.
        under_18 = age < support_test.age_threshold
        # IRC 1(g)(2)(A)(ii)(I): age 18, or 19-23 and a full-time student.
        meets_older_child_age = age < where(
            is_student, age_limit.student, age_limit.non_student
        )
        # IRC 1(g)(2)(A)(ii)(II): earned income (IRC 911(d)(2)) does not
        # exceed one-half of the child's support. Every living person has
        # some support, so zero means nobody reported it, and the model
        # estimates it, as amt_kiddie_tax_applies does for filers.
        earned = max_(
            person("adjusted_earnings", period)
            - person("taxable_strike_benefits", period),
            0,
        )
        reported_support = person("care_and_support_costs", period)
        estimated_support = person("estimated_care_and_support_costs", period)
        support = where(reported_support > 0, reported_support, estimated_support)
        meets_support_test = earned <= support_test.rate * support
        meets_age_and_support = under_18 | (meets_older_child_age & meets_support_test)

        # IRC 1(g)(4)(A): net unearned income is positive only when unearned
        # income exceeds twice the IRC 63(c)(5)(A) dependent standard
        # deduction floor.
        threshold = 2 * p.deductions.standard.dependent.amount
        unearned_income = person("dependent_unearned_income", period)
        return meets_age_and_support & (unearned_income > threshold)
