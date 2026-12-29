from policyengine_us.model_api import *


class mt_loss_ald_reallocation(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Montana reallocation of business and capital losses between spouses"
    unit = USD
    documentation = (
        "Federal loss deduction less the loss allowed in each Form 2 column. "
        "In 2021–23 Schedule C losses follow the owner when they are the "
        "only business items and the allowable amount is known. Capital "
        "losses and unresolved business losses retain the equal split."
    )
    definition_period = YEAR
    defined_for = "mt_married_filing_separately_on_same_return_eligible"
    reference = (
        "https://sosmt.gov/wp-content/uploads/attachments/MAR10-05.pdf#page=35",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=10",
        # PDF pages 11, 21
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=11",
        # PDF pages 12, 23
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=12",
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
        federal = person("loss_ald_person", period)
        # Preserve the original float32 result for unchanged returns.
        fallback = (federal - loss_ald * equal_share).astype(federal.dtype)
        if period.start.year < 2021:
            return fallback

        unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period)
        status = unit("filing_status", period)
        other = (
            (person("farm_operations_income", period) != 0)
            | (person("rental_income", period) != 0)
            | (person("farm_rent_income", period) != 0)
            | (person("estate_income", period) != 0)
            | (person("partnership_s_corp_income", period) != 0)
        )
        schedule_c_only = (
            (status == status.possible_values.JOINT)
            & (unit("other_net_gain", period) == 0)
            & ~unit.any(filer & other)
        )

        # Match limited_business_loss at federal storage precision first.
        se = filer * person("self_employment_income", period)
        sstb = filer * person("sstb_self_employment_income", period)
        limits = parameters(period).gov.irs.ald.loss.max
        raw_loss = max_(0, -se) + max_(0, -sstb)
        joint_limit = unit.sum(max_(0, se) + max_(0, sstb)) + limits.JOINT
        expected = min_(unit.sum(raw_loss), joint_limit)
        business = unit("limited_business_loss", period)
        gains_offset = unit("capital_losses_allowed_against_gains", period)
        net_capital = unit("limited_capital_loss", period)
        reconciled = (business == expected.astype(business.dtype)) & (
            loss_ald == business + gains_offset + net_capital
        )

        # Read each annual source as whole cents before adding in double
        # precision. A small second loss can vanish in the federal sum.
        se = np.round(se.astype(np.float64) * 100)
        sstb = np.round(sstb.astype(np.float64) * 100)
        loss = max_(0, -se) + max_(0, -sstb)
        profit = max_(0, se) + max_(0, sstb)
        allowed = min_(loss, profit + limits.SINGLE * 100)
        if period.start.year == 2021:
            # Only the ownership rule is documented for this year.
            schedule_c_only = schedule_c_only & ~unit.any(loss > allowed)

        # Restore cents lost in the federal sum only for an owner whose
        # full loss was deducted without a joint cap or capital component.
        capital = loss_ald - business
        full_loss = (
            (unit.sum(raw_loss) <= joint_limit) & (federal == raw_loss) & (capital == 0)
        )
        adjustment = where(
            full_loss,
            (loss - allowed) / 100,
            federal.astype(np.float64) - allowed / 100 - capital * equal_share,
        )
        use_owner = schedule_c_only & reconciled & (business > 0) & filer
        return where(use_owner, adjustment, fallback)
