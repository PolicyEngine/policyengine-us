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
        "return's only business losses and the amount each owner may deduct "
        "is known. Other business income doesn't change that as long as the "
        "single Form 461 threshold covers each owner's loss. A net capital "
        "loss beside such a loss stays with the spouse who had it. A Form "
        "4797 gain up to the amount of such a loss counts as its owner's if the "
        "other spouse has no business income or loss. With a larger gain or two "
        "owners the return retains the equal split. So do all other losses."
    )
    definition_period = YEAR
    defined_for = "mt_married_filing_separately_on_same_return_eligible"
    reference = (
        "https://sosmt.gov/wp-content/uploads/attachments/MAR10-05.pdf#page=35",
        # PDF pages 10, 15
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=10",
        # PDF pages 11, 15, 21
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=11",
        # PDF pages 12, 17, 23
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
        # Other business income leaves a Schedule C loss with its owner. Any
        # other business loss keeps the equal split.
        net_gain = unit("other_net_gain", period)
        other_income = net_gain > 0
        other_loss = net_gain < 0
        has_business = False
        for source in [
            "farm_operations_income",
            "rental_income",
            "farm_rent_income",
            "estate_income",
            "partnership_s_corp_income",
        ]:
            amount = filer * person(source, period)
            has_business = has_business | (amount != 0)
            other_income = other_income | unit.any(amount > 0)
            other_loss = other_loss | unit.any(amount < 0)
        owner_known = (status == status.possible_values.JOINT) & ~other_loss

        # Match limited_business_loss at federal storage precision first.
        se = filer * person("self_employment_income", period)
        sstb = filer * person("sstb_self_employment_income", period)
        # A Form 4797 gain is entered for the return, and nothing says whose it
        # is. If only one spouse has a business, a gain up to the loss counts
        # as that spouse's. That brings both columns nearer to Form 2 even if
        # the property belonged to both. A larger gain wouldn't, so the return
        # keeps the equal split then, and also if both have a business.
        has_business = has_business | (se != 0) | (sstb != 0)
        one_owner = unit.sum(has_business) == 1
        owner_known = owner_known & ((net_gain == 0) | one_owner)
        own_gain = has_business * net_gain - person(
            "other_net_gain_gross_income", period
        )
        limits = parameters(period).gov.irs.ald.loss.max
        raw_loss = max_(0, -se) + max_(0, -sstb)
        owner_known = owner_known & (net_gain <= unit.sum(raw_loss))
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
        # Only the ownership rule is documented for 2021. In 2022 and 2023,
        # other business income could raise a column's own limit. In both
        # cases the model falls back to the equal split for a loss above the
        # single threshold.
        limit_unknown = other_income | (period.start.year == 2021)
        owner_known = owner_known & ~(limit_unknown & unit.any(loss > allowed))

        # Restore cents lost in the federal sum only for an owner whose
        # full loss was deducted without a joint cap or capital component.
        capital = loss_ald - business
        # The net capital loss stays with the spouse who had it, as in
        # loss_ald_person. Losses set against gains keep the equal split.
        own_capital = person("limited_capital_loss_person", period)
        full_loss = (
            (unit.sum(raw_loss) <= joint_limit) & (federal == raw_loss) & (capital == 0)
        )
        adjustment = where(
            full_loss,
            (loss - allowed) / 100,
            federal.astype(np.float64)
            - allowed / 100
            - own_capital
            - gains_offset * equal_share,
        )
        use_owner = owner_known & reconciled & (business > 0) & filer
        return where(use_owner, adjustment + own_gain, fallback)
