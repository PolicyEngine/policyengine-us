from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def excluded_minor(person, period, p):
    year = period.this_year
    applicant = person("is_tax_unit_head_or_spouse", year)
    # June 2025 Subsidy Manual household rules and BEES 8.3.1–8.3.2.
    # A separate return alone does not establish an applicant or partner.
    if period.start >= (2025, 6, 1):
        applicant = applicant & (person.tax_unit("tax_unit_count_dependents", year) > 0)
    return (person("age", year) < p.child_earned_income_exclusion_age) & ~applicant


class sd_cca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Dakota CCA countable income"
    definition_period = MONTH
    defined_for = StateCode.SD

    reference = (
        "https://sdlegislature.gov/api/Rules/Rule/67:47:01:05.01.html?all=true",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=37",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        gross_income = spm_unit("sd_cca_gross_income", period)
        supplied = reported(spm_unit, "sd_cca_gross_income", period)
        if supplied.any() and not supplied.all():
            gross_income = where(
                supplied, gross_income, add(spm_unit, period, p.sources)
            )
        person = spm_unit.members
        # Self-employment income is floored at zero per person (Section 6), so
        # the child exclusion and 4% disregard operate on the same figure that
        # entered gross income.
        person_earned = add(
            person,
            period,
            ["employment_income", "sd_cca_self_employment_income"],
        )
        is_excluded_minor = excluded_minor(person, period, p)
        excluded_minor_earned_income = spm_unit.sum(is_excluded_minor * person_earned)
        # A 4% standard deduction applies to all remaining earned income,
        # including the earnings of a minor applicant.
        counted_earned_income = spm_unit.sum(~is_excluded_minor * person_earned)
        earned_disregard = max_(counted_earned_income, 0) * p.earned_income_disregard
        # Court-ordered child support paid out is deducted.
        child_support_expense = add(spm_unit, period, ["child_support_expense"])
        return max_(
            gross_income
            - excluded_minor_earned_income
            - earned_disregard
            - child_support_expense,
            0,
        )
