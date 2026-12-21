from policyengine_us.model_api import *


class ar_inflation_relief_credit_person(Variable):
    value_type = float
    entity = Person
    label = "Arkansas inflation relief income-tax credit for each individual"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023S1/Public/ACT6.pdf#page=5",
    )

    def formula(person, period, parameters):
        # the Arkansas inflationary relief tax credit is calculated based on net taxable income
        # mentioned in individual income tax return form AR1000F line 28
        filing_separately = person.tax_unit("ar_files_separately", period)
        # When using the low income tax table, the standard deduction is
        # built in, so net taxable income equals AGI. Otherwise it equals
        # AGI minus deductions (the regular taxable income).
        net_income_joint = person("ar_net_taxable_income_joint", period)
        joint_income = person.tax_unit.sum(net_income_joint)
        indiv_income = person("ar_taxable_income_indiv", period)
        income = where(filing_separately, indiv_income, joint_income)
        p = parameters(period).gov.states.ar.tax.income.credits.inflationary_relief
        filing_status = person.tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        has_spouse = person.tax_unit.any(person("is_tax_unit_spouse", period))
        # A married couple filing combined (status 4) computes the credit for
        # each spouse separately in the single-filer table (max $150; phased
        # out from $87,000 in 2022 under Act 1 of 2022S3 and $89,600 in 2023
        # under Act 6 of 2023S1 §4), per the Inflationary Relief Credit
        # Worksheet. A married couple filing a joint Arkansas return (status 2)
        # uses the joint table (max $300; phased out from $174,000 in 2022 and
        # $179,200 in 2023) on combined income and splits it in half, even if
        # their federal filing_status is SEPARATE.
        true_joint = ~filing_separately & (
            (filing_status == statuses.JOINT)
            | ((filing_status == statuses.SEPARATE) & has_spouse)
        )
        credit_status = statuses.encode(
            where(
                filing_separately,
                statuses.SEPARATE,
                where(true_joint, statuses.JOINT, filing_status.decode()),
            )
        )
        max_amount = p.max_amount[credit_status]
        reduction_start = p.reduction.start[credit_status]
        increment = p.reduction.increment[credit_status]
        reduction_per_increment = p.reduction.amount[credit_status]
        excess = max_(income - reduction_start, 0)
        increments = np.ceil(excess / increment)
        total_reduction_amount = increments * reduction_per_increment
        # Attribute the maximum amount to each spouse equally only when the
        # couple files a true joint return (combined filers already use their
        # own individual income above).
        divisor = where(true_joint, 2, 1)
        # Act 6 of 2023S1 §4 / Act 1 of 2022S3: requires net taxable income of
        # at least $1, and on a married-filing-separately-on-same-return
        # (Status 4) return each spouse's credit is limited to that spouse's
        # individual tax liability so unused credit cannot offset the other spouse.
        credit = (
            where(income >= 1, max_(max_amount - total_reduction_amount, 0), 0)
            / divisor
        )
        married = (filing_status == statuses.JOINT) | (
            filing_status == statuses.SEPARATE
        )
        combined_separate = filing_separately & married
        indiv_tax = person("ar_income_tax_before_non_refundable_credits_indiv", period)
        credit = where(combined_separate, min_(credit, indiv_tax), credit)
        # The credit is only allocated to the head and spouse, not dependents.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return credit * head_or_spouse
