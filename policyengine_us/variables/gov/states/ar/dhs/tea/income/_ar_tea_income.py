from policyengine_us.model_api import where


def ssi_recipients(members, period):
    return members("receives_ssi", period) | (members("ssi", period) > 0)


def ssi_income_disregarded(members, period, tea):
    # Sections 2201 and 2310 exclude SSI recipients' income once they leave the unit.
    disregards_recipients = (
        tea.payment_standard.excludes_ssi_recipients
        | tea.income.disregards_ssi_recipient_income
    )
    return disregards_recipients & ssi_recipients(members, period)


def countable_gross_earned_income(spm_unit, period, tea):
    members = spm_unit.members
    earnings = members("tanf_gross_earned_income", period)
    child_earnings_disregarded = (
        tea.income.disregards_child_earnings
        & members("is_child", period.this_year)
        & ~members("ar_tea_minor_parent_is_head", period)
    )
    disregard = child_earnings_disregarded | ssi_income_disregarded(
        members, period, tea
    )
    return spm_unit.sum(where(disregard, 0, earnings))


def countable_unearned_income(spm_unit, period, tea):
    members = spm_unit.members
    unearned = members("tanf_gross_unearned_income", period)
    disregard = ssi_income_disregarded(members, period, tea)
    if tea.income.disregards_ssi_recipient_income:
        disregard = disregard | members("ar_tea_has_protected_ssi_medicaid", period)
    return spm_unit.sum(where(disregard, 0, unearned))
