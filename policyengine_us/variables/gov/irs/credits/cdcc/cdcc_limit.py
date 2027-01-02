from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_part_iii_line_15,
)


def credit_exclusion(tax_unit, period, parameters):
    """Form 2441 lines 28 and 30, without changing the gross-income exclusion."""
    computed = tax_unit("dependent_care_assistance_exclusion", period)
    person = tax_unit.members
    reported = person("taxable_dependent_care_benefits_reported", period)
    if not (reported >= 0).any():
        return computed

    benefits = form_2441_part_iii_line_15(person, period)
    reporting = (reported >= 0) & (benefits > 0)
    # Without qualified expenses the computed exclusion is zero. A positive one
    # was entered for the return, so it stays.
    use_report = (
        (tax_unit.sum(reporting) > 0)
        & (tax_unit("dependent_care_assistance_qualified_expenses", period) <= 0)
        & (computed <= 0)
    )
    if not use_report.any():
        return computed

    implied = tax_unit.sum(where(reporting, max_(benefits - reported, 0), 0))
    p = parameters(period).gov.irs.gross_income.dependent_care_assistance_programs
    cap = where(
        tax_unit("cdcc_treated_as_unmarried", period),
        p.reduction_amount["SINGLE"],
        p.reduction_amount[tax_unit("filing_status", period)],
    )
    earnings = tax_unit("min_head_spouse_earned", period)
    return where(use_report, max_(0, min_(implied, min_(cap, earnings))), computed)


class cdcc_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "CDCC-relevant care expense limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#c",
        "https://uscode.house.gov/us/usc/t26/s21/#e-10",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits.cdcc
        capped_count_cdcc_eligible = tax_unit("capped_count_cdcc_eligible", period)
        # Section 21(e)(10) limits the credit. Keep the section 21(b)
        # count used by section 129 and independent state rules intact.
        person = tax_unit.members
        # 26 CFR 1.21-2(a)(1), (3)-(4): count everyone qualifying at any
        # time, even if all the expenses were for a different child.
        turning = person("cdcc_child_turning_13", period)
        capped_count_cdcc_eligible = min_(
            p.eligibility.max, capped_count_cdcc_eligible + tax_unit.sum(turning)
        )
        tin = has_taxpayer_number(person, period)
        if not tin.all():
            eligible = person("is_cdcc_eligible", period) | turning
            filer = person("is_tax_unit_head_or_spouse", period)
            identified = eligible & tin
            count = tax_unit.sum(identified & ~filer) + tax_unit.any(identified & filer)
            capped_count_cdcc_eligible = where(
                tax_unit.any(eligible & ~tin),
                min_(count, capped_count_cdcc_eligible),
                capped_count_cdcc_eligible,
            )
        dollar_limit = p.max * capped_count_cdcc_eligible
        # IRC section 21(c) flush language: the $3,000 / $6,000 dollar limit
        # "shall be reduced by the aggregate amount excludable from gross
        # income under section 129 for the taxable year." This is the Form
        # 2441 Part III -> Part II reconciliation (line 27 minus line 28).
        exclusion = credit_exclusion(tax_unit, period, parameters)
        return max_(dollar_limit - exclusion, 0)
