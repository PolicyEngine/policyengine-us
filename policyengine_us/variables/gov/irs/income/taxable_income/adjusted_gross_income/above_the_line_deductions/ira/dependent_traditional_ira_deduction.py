from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_income_and_deductions,
    waiver_pay_outside_dependent_agi,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    care_benefits_are_open,
    dependent_line_1e,
)
from policyengine_us.variables.household.expense.retirement.ira_compensation import (
    dependent_ira_compensation,
    ira_compensation_without_line_1e,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    _is_supplied,
    supplied_amount,
    traditional_ira_contributions_without_spousal_rule,
)


def dependent_traditional_ira_deduction_amount(
    person, period, parameters, with_line_1e=True
):
    """A tax unit dependent's IRC 219 deduction on their own return.

    Without line 1e, their taxable dependent care benefits count neither as
    compensation nor in modified AGI, and the income is added in 32 bits.
    """
    p = parameters(period).gov.irs.ald.ira.phase_out
    retirement = parameters(period).gov.irs.gross_income.retirement_contributions
    catch_up = person("age", period) >= retirement.catch_up.age_threshold
    dollar_limit = retirement.limit.ira + catch_up * retirement.catch_up.limit.ira
    compensation = dependent_ira_compensation(person, period, parameters, with_line_1e)
    is_open = care_benefits_are_open(person, period, parameters)
    if is_open.any() and supplied_amount(person, "ira_compensation", period) is None:
        # Until line 26 is known, preserve the same compensation on both
        # paths, including the treatment of an input for another year.
        previous = (
            person("ira_compensation", period)
            if _is_supplied(person.simulation, "ira_compensation", period)
            else ira_compensation_without_line_1e(person, period)
        )
        compensation = where(is_open, previous, compensation)
    # IRC 408(o)(5) lets excluded waiver pay support nondeductible contributions,
    # those to a Roth IRA included (IRS Pub. 4491, page 17-7). So it counts for
    # what can be paid in. IRC 219(b)(1)(B) keeps it out of the limit below.
    payable = compensation
    if supplied_amount(person, "ira_compensation", period) is None:
        payable = compensation + waiver_pay_outside_dependent_agi(
            person, period, parameters
        )
    # The spousal rule never reaches a dependent, so their contributions
    # are figured on their own limit. This avoids the filer's filing
    # status, which itself depends on who is a dependent.
    contributions = traditional_ira_contributions_without_spousal_rule(
        person, period, min_(dollar_limit, payable)
    )
    active = person("ira_active_participant", period)
    lives_with_spouse = person("dependent_lives_with_spouse", period)
    start = where(lives_with_spouse, p.start.SEPARATE, p.start.SINGLE)
    width = where(lives_with_spouse, p.width.SEPARATE, p.width.SINGLE)
    # IRC 219(g)(3)(A): modified AGI is figured without this deduction and
    # after IRC 86, so it includes the taxable Social Security figured
    # before the IRA deduction (Pub. 590-A, Appendix B, Worksheet 1).

    def modified_agi(with_line_1e):
        # Whole cents, because the phaseout moves in $10 steps.
        income, deductions = dependent_income_and_deductions(
            person, period, parameters, whole_cents=with_line_1e
        )
        other_deductions = [
            d for d in deductions if d != "dependent_traditional_ira_deduction"
        ]
        deducted = add(person, period, other_deductions)
        if with_line_1e:
            # Line 1e counts, because 219(g)(3)(A)(ii) does not set IRC 129
            # aside.
            income = income + dependent_line_1e(person, period, parameters)
            deducted = np.round(np.float64(deducted), 2)
        agi_before_ira = income - deducted
        taxable_social_security = dependent_taxable_social_security_amount(
            person,
            period,
            parameters,
            agi_before_ira + person("tax_exempt_interest_income", period),
        )
        magi = np.float64(agi_before_ira + taxable_social_security)
        return np.round(magi, 2) if with_line_1e else magi

    magi = modified_agi(with_line_1e)
    if with_line_1e and is_open.any():
        magi = where(is_open, modified_agi(with_line_1e=False), magi)
    fraction = clip((magi - start) / width, 0, 1)
    # Section 219(g)(2)(C) rounds the reduction down to a multiple of $10.
    reduction = (
        np.floor(np.round(dollar_limit * fraction, 6) / p.rounding_interval)
        * p.rounding_interval
    )
    phased_limit = where(
        magi >= start + width,
        0,
        max_(p.minimum, dollar_limit - reduction),
    )
    # IRC 219(g)(1) also reaches a spouse who is not covered. A dependent
    # living with a covered spouse files separately, so the separate
    # range applies; one living apart all year is treated as unmarried
    # (219(g)(4)) and the spouse's coverage is disregarded.
    spouse_active = person.marital_unit.sum(active) > active.astype(int)
    phased = active | (lives_with_spouse & spouse_active)
    limit = min_(compensation, where(phased, phased_limit, dollar_limit))
    return min_(contributions, limit) * person("traditional_ira_age_eligible", period)


class dependent_traditional_ira_deduction(Variable):
    value_type = float
    entity = Person
    label = "Dependent's traditional IRA deduction on their own return"
    unit = USD
    documentation = (
        "The IRC 219 deduction a tax unit dependent takes on their own return "
        "for their own traditional IRA contributions. It is limited to the "
        "dependent's compensation and the dollar limit. An active participant "
        "in an employer plan is phased out on the single schedule (the "
        "separate schedule if they live with their spouse), using their own "
        "modified AGI, which includes the taxable Social Security figured "
        "before this deduction. A dependent living with a covered spouse is "
        "phased out on the separate schedule even if not covered. The filer's "
        "traditional_ira_deduction excludes dependents, whose contributions "
        "are not on the filer's return. If Form 2441 line 26 is open, the "
        "deduction and the dependent's adjusted gross income retain their "
        "previous treatment of waiver pay and care benefits until "
        "taxable_dependent_care_benefits_reported or the taxable amount is supplied."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/219#b_1",
        "https://www.law.cornell.edu/uscode/text/26/219#g",
        "https://www.irs.gov/publications/p590a",
    )

    def formula(person, period, parameters):
        return dependent_traditional_ira_deduction_amount(person, period, parameters)
