from policyengine_us.model_api import where


def ssi_recipients(members, period):
    return members("receives_ssi", period) | (members("ssi", period) > 0)


def countable_gross_earned_income(spm_unit, period, income):
    members = spm_unit.members
    earnings = members("tanf_gross_earned_income", period)
    year = period.this_year
    minor_parent_head = members("is_parent", year) & members(
        "is_household_head", period
    )
    child_earnings_disregarded = (
        income.disregards_child_earnings
        & members("is_child", year)
        & ~minor_parent_head
    )
    ssi_income_disregarded = income.disregards_ssi_recipient_income & ssi_recipients(
        members, period
    )
    return spm_unit.sum(
        where(child_earnings_disregarded | ssi_income_disregarded, 0, earnings)
    )


def countable_unearned_income(spm_unit, period, income):
    members = spm_unit.members
    unearned = members("tanf_gross_unearned_income", period)
    ssi_income_disregarded = income.disregards_ssi_recipient_income & ssi_recipients(
        members, period
    )
    return spm_unit.sum(where(ssi_income_disregarded, 0, unearned))
