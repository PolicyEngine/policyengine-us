from policyengine_us.model_api import *


def _tax_liability(tax_unit, period, parameters):
    # SB 1734 (Laws 2023, ch. 147, sec. 3.N.4) defines tax liability as
    # tax "minus the sum of nonrefundable and refundable income tax
    # credits claimed" under title 43, chapter 10, article 5 - i.e.,
    # after all credits. The statute's definition also ADDS "any amount
    # of recaptured income tax credits" and the taxpayer's Arizona small
    # business (Form 140-SBI) income tax liability. Neither is modeled
    # here: recapture is not modeled at all, and SBI income remains in
    # regular taxable income, which approximates the combined liability.
    # The rebate itself is a session-law payment, not an article 5
    # credit, so it is excluded here.
    credits = parameters(period).gov.states.az.tax.income.credits.refundable
    others = [name for name in credits if name != "az_families_tax_rebate"]
    tax = tax_unit("az_income_tax_before_refundable_credits", period)
    return tax - add(tax_unit, period, others)


class az_families_tax_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona Families Tax Rebate"
    documentation = (
        "One-time Arizona Families Tax Rebate paid in 2023 and determined from the "
        "2021 return. PolicyEngine attributes it to eligibility tax year 2021 through "
        "az_refundable_credits. Its standalone formula can calculate an amount in "
        "other years. It enters the refundable-credit total only in 2021. "
        "To check earlier liability, enter the state, incomes and everyone's "
        "age for 2020 and, if needed, 2019. Enter another state for a year "
        "without a full-year Arizona return."
    )
    unit = USD
    reference = (
        "https://www.azleg.gov/legtext/56leg/1R/laws/0147.pdf#page=4",
        "https://www.azleg.gov/legtext/56leg/1R/laws/0147.pdf#page=6",
        "https://azdor.gov/individuals/arizona-families-tax-rebate",
        "https://www.azleg.gov/ars/43/01073-01.htm",
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2021_140i-2D.pdf#page=4",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        # The Arizona Families Tax Rebate is a one-time payment based on
        # 2021 tax returns. Eligibility requires at least $1 of AZ income
        # tax liability and having claimed dependents.
        p = parameters(period).gov.states.az.tax.income.rebate

        has_tax_liability = (
            _tax_liability(tax_unit, period, parameters) >= p.min_tax_liability
        )
        # Section 3(A) also accepts liability in 2020 or 2019. Each
        # intervening Arizona return must match the 2021 filing status.
        first = earliest_input_year(tax_unit.simulation)
        if period.start.year == 2021 and first is not None:
            status = tax_unit("az_filing_status", period)
            age = tax_unit.members("age", period)
            same_return = tax_unit.filled_array(True)
            for back in (1, 2):
                earlier = period.offset(-back, "year")
                if earlier.start.year < first:
                    break
                in_arizona = tax_unit.household("state_code_str", earlier) == "AZ"
                same_status = tax_unit("az_filing_status", earlier) == status
                # A blank age reads as 40. Nobody was older in the earlier year.
                older = tax_unit.members("age", earlier) > age
                same_return = (
                    same_return & in_arizona & same_status & ~tax_unit.any(older)
                )
                has_tax_liability = has_tax_liability | (
                    same_return
                    & (
                        _tax_liability(tax_unit, earlier, parameters)
                        >= p.min_tax_liability
                    )
                )

        person = tax_unit.members
        # The rebate counts each dependent for whom the 2021 return claimed
        # the dependent tax credit (sec. 3(A), (D)). That credit needs an IRC
        # 152 dependent (A.R.S. 43-1001(3)), and a return on which the filer
        # (or, if joint, either spouse) can be claimed as a dependent has none
        # (IRC 152(b)(1)). The rebate is computed on the 2021 return, so this
        # reads the 2021 inputs.
        # The would-be claimant's filing exception (not required to file and
        # filing only for a refund, Publication 501) restores the dependents.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        exempt = person("az_parents_grandparents_exemption", period) > 0
        dependent = (
            person("is_tax_unit_dependent", period)
            & ~tax_unit.project(filer_is_dependent)
            & ~exempt
        )
        # Sec. 3(A) asks for a dependent tax credit claimed on the return.
        # A.R.S. 43-1073.01(C) takes 5 percent off for each $1,000 of income, or
        # part of it, above $200,000 ($400,000 on a joint return), so nothing is
        # left above $219,000 ($419,000). Amounts on the return are rounded to
        # whole dollars. The credit starts with 2019.
        filing_status = tax_unit("filing_status", period)
        if period.start.year >= 2019:
            p_credit = parameters(period).gov.states.az.tax.income.credits
            reduction = p_credit.dependent_credit.reduction
            # Core stores SINGLE for a couple without a filing status when
            # another return in the calculation enters one.
            single = filing_status == filing_status.possible_values.SINGLE
            unstated = single & tax_unit("tax_unit_married", period)
            start = where(
                unstated, reduction.start.JOINT, reduction.start[filing_status]
            )
            income = np.floor(tax_unit("adjusted_gross_income", period) + 0.5)
            steps = np.ceil((income - start) / reduction.increment)
            has_credit = steps * reduction.percentage < 1
            dependent = dependent & tax_unit.project(has_credit)
        age = person("age", period)

        # Get counts by age group for max dependent limit prioritization
        # Young dependents (higher value) are prioritized over older dependents
        age_threshold = p.age_threshold
        young_dependent = dependent & (age < age_threshold)
        older_dependent = dependent & (age >= age_threshold)

        young_count = tax_unit.sum(young_dependent)
        older_count = tax_unit.sum(older_dependent)

        max_dependents = p.max_dependents[filing_status]

        # Prioritize young dependents since they have higher value
        young_counted = min_(young_count, max_dependents)
        remaining_slots = max_(max_dependents - young_counted, 0)
        older_counted = min_(older_count, remaining_slots)

        # Get amount per dependent by age using bracket calculation
        # calc(0) returns young dependent amount, calc(17) returns older amount
        young_amount = young_counted * p.amount.calc(0)
        older_amount = older_counted * p.amount.calc(age_threshold)

        rebate_amount = young_amount + older_amount

        return has_tax_liability * rebate_amount
