from policyengine_us.model_api import *


def form_2441_line_15(person, period):
    """Each person's part of Form 2441 line 15 (FTB 3506 line 16).

    Line 12 benefits less the part forfeited or carried forward (line 14).
    Line 13, prior-year benefits used this year, is not modeled. A person's
    line 14 comes out of their own line 12, so the result is floored at zero
    for each person, and a negative entry on either line counts as zero.
    """
    line_12 = person("dependent_care_employer_benefits", period)
    line_14 = max_(
        person(
            "dependent_care_employer_benefits_forfeited_or_carried_forward",
            period,
        ),
        0,
    )
    return max_(line_12 - line_14, 0)


def form_2441_part_iii_line_15(person, period):
    """Each person's part of line 15 on the filer's return.

    Part III is for benefits "you (or your spouse if filing jointly)"
    received (Form 2441 instructions, page 1), so a tax unit dependent's
    benefits go on their own Form 2441. irs_gross_income uses the same test
    to put a member's wages on the filer's return.
    """
    return form_2441_line_15(person, period) * ~person("is_tax_unit_dependent", period)


class dependent_care_employer_benefits(Variable):
    value_type = float
    entity = Person
    label = "Dependent care benefits received from an employer"
    documentation = (
        "Dependent care assistance received as an employee (W-2 box 10, Form "
        "2441 line 12), not counting box 10 amounts the employer already "
        "reported as box 1 wages. Treated as a pre-tax payroll deduction "
        "included in employment_income, like a dependent care flexible "
        "spending account salary reduction: it is subtracted from income tax "
        "wages (irs_employment_income) and from FICA and FUTA wages "
        "(payroll_tax_gross_wages). The part received, which is what is left "
        "after amounts forfeited or carried forward, returns as "
        "taxable_dependent_care_benefits to the extent it is above the IRC "
        "129 exclusion. Report amounts later forfeited or carried forward "
        "here too, as box 10 does, and also in "
        "dependent_care_employer_benefits_forfeited_or_carried_forward "
        "(Form 2441 line 14)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/129#a_1",
        "https://www.law.cornell.edu/uscode/text/26/3121#a_18",
        "https://www.law.cornell.edu/uscode/text/26/3306#b_13",
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=5",
    )
