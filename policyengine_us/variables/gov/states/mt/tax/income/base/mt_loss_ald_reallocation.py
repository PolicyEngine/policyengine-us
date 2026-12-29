from policyengine_us.model_api import *


class mt_loss_ald_reallocation(Variable):
    value_type = float
    entity = Person
    label = "Montana reallocation of business and capital losses between spouses"
    unit = USD
    documentation = (
        "In separate columns for 2021–23, a single owner's fully allowed "
        "Schedule C loss within the single Form 461 limit stays with its "
        "owner when it accounts for the entire deduction. Otherwise the "
        "model adds each spouse's federal loss deduction less half the "
        "return's deduction to federal AGI. This equal split approximates "
        "unmodeled rules including the ARM 42.15.206(3) capital loss "
        "elections and separate Form 461 calculations. From 2024 spouses no longer "
        "file separately on the same form, and Montana no longer allocates "
        "losses between them."
    )
    definition_period = YEAR
    defined_for = "mt_married_filing_separately_on_same_return_eligible"
    reference = (
        "https://sosmt.gov/wp-content/uploads/attachments/MAR10-05.pdf#page=35",
        # Form 2 instructions: the owner reports sole proprietorship income.
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=10",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=11",
        # PDF pages 12, 23
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=12",
        # 2024 Form 2 instructions, page i: "Capital losses, passive losses,
        # and excess business losses will no longer be allocated by spouse".
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=5",
    )

    def formula(person, period, parameters):
        if not above_the_line(parameters, period, ["loss_ald"]):
            # A reform repealed the deduction, so neither spouse's federal AGI
            # has a loss to divide.
            return 0
        loss_ald = person.tax_unit("loss_ald", period)
        equal_share = filer_share(person, period, 0 * loss_ald)
        own_loss = person("loss_ald_person", period)
        adjustment = own_loss - loss_ald * equal_share
        if not 2021 <= period.start.year <= 2023:
            return adjustment

        # Require one Schedule C entry among the filers. The entire federal
        # deduction must be that business loss and already belong to its owner.
        filer = person("is_tax_unit_head_or_spouse", period)
        business = person("self_employment_income", period)
        sstb = person("sstb_self_employment_income", period)
        entries = person.tax_unit.sum(filer & (business != 0)) + person.tax_unit.sum(
            filer & (sstb != 0)
        )
        single_limit = parameters(period).gov.irs.ald.loss.max.SINGLE
        owner = (
            filer
            & (entries == 1)
            & (loss_ald > 0)
            & (loss_ald <= single_limit)
            & (loss_ald == -(business + sstb))
            & (loss_ald == person.tax_unit("limited_business_loss", period))
            & (loss_ald == own_loss)
        )
        return where(person.tax_unit.any(owner), 0, adjustment)
