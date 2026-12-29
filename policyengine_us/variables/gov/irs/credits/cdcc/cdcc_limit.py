from policyengine_us.model_api import *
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
    use_report = (tax_unit.sum(reporting) > 0) & (
        tax_unit("dependent_care_assistance_qualified_expenses", period) <= 0
    )
    if not use_report.any():
        return computed

    # Replace only the reporting filer's proportional share of line 25.
    total = tax_unit.sum(benefits)
    unreported = tax_unit.sum(where(reporting, 0, benefits))
    share = np.divide(unreported, total, out=np.zeros_like(total), where=total > 0)
    implied = tax_unit.sum(where(reporting, max_(benefits - reported, 0), 0))
    p = parameters(period).gov.irs.gross_income.dependent_care_assistance_programs
    cap = where(
        tax_unit("cdcc_treated_as_unmarried", period),
        p.reduction_amount["SINGLE"],
        p.reduction_amount[tax_unit("filing_status", period)],
    )
    earnings = tax_unit("min_head_spouse_earned", period)
    limit = min_(total, min_(cap, earnings))
    return where(use_report, max_(0, min_(implied + computed * share, limit)), computed)


class cdcc_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "CDCC-relevant care expense limit"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s21/#c"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits.cdcc
        capped_count_cdcc_eligible = tax_unit("capped_count_cdcc_eligible", period)
        dollar_limit = p.max * capped_count_cdcc_eligible
        # IRC section 21(c) flush language: the $3,000 / $6,000 dollar limit
        # "shall be reduced by the aggregate amount excludable from gross
        # income under section 129 for the taxable year." This is the Form
        # 2441 Part III -> Part II reconciliation (line 27 minus line 28).
        exclusion = credit_exclusion(tax_unit, period, parameters)
        return max_(dollar_limit - exclusion, 0)
