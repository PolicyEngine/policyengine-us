from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_earned_income import (
    members_countable_earnings,
)
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_unearned_income import (
    monthly_unearned,
)


class md_tca_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0904%20Deductions%20and%20Expenses%20rev%2011.22.1.doc",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0907%20Income%20Calculation%20of%20Ineligible%20Member%20rev%2011.22.doc",
    )
    documentation = "For TCA, child_support_expense represents verified payments to people outside the assistance unit."

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["md_tca_countable_earned_income", "md_tca_countable_unearned_income"],
        )

    def formula_2022_12_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca.income.deductions.earned
        rate = where(spm_unit("is_tanf_enrolled", period), p.recipient, p.applicant)
        earnings = spm_unit("md_tca_countable_earned_income", period)
        return net_countable_income(spm_unit, period, parameters, earnings, rate)


def net_countable_income(spm_unit, period, parameters, earnings, wage_rate):
    income, unit_support = income_before_unit_support(
        spm_unit, period, parameters, earnings, wage_rate
    )
    return income - min_(unit_support, max_(income, 0))


def income_before_unit_support(spm_unit, period, parameters, earnings, wage_rate):
    person = spm_unit.members
    # "Remember to drop cents when calculating earnings and deductions" (the note
    # that ends TCA Manual 904). Rounding to cents first undoes float error.
    support_paid = max_(person("child_support_expense", period), 0)
    support_paid = np.floor(in_cents(support_paid) / 100)
    immigration_status = person("immigration_status", period.this_year)
    undocumented = immigration_status == immigration_status.possible_values.UNDOCUMENTED
    # An SSI recipient is outside the unit, and none of that person's income
    # counts, not even a share (TCA Manual 907.2 B).
    on_ssi = person("ssi", period) > 0
    excluded = person("md_tca_excluded_adult_child", period)
    prorated = undocumented & ~on_ssi & ~excluded
    # COMAR 07.03.03.13 A(3): take the disregards of E(3) off an undocumented
    # member's own income, divide by the unit's size plus that member, and
    # multiply by the unit's size. Dropping fractions of a cent keeps later
    # rounding from raising the income to the next dollar.
    own_earnings = members_countable_earnings(
        spm_unit, period, parameters, earnings, wage_rate
    )
    # A child's own receipts stay in the share, even for a young parent
    # who is neither tax unit head nor spouse.
    own_unearned, _, _ = monthly_unearned(person, period, parameters)
    own_income = prorated * in_cents(own_earnings + own_unearned)
    after_support = max_(own_income - in_cents(support_paid), 0)
    size = spm_unit("md_tca_assistance_unit_size", period)
    counted = np.floor(spm_unit.sum(after_support) * size / (size + 1))
    not_counted = (spm_unit.sum(own_income) - counted) / 100
    unearned = spm_unit("md_tca_countable_unearned_income", period)
    income = earnings + unearned - not_counted
    # Support that a unit member pays comes off the unit's income (E(3)(d)).
    in_unit = ~(undocumented | on_ssi | excluded)
    unit_support = spm_unit.sum(support_paid * in_unit)
    return income, unit_support


def in_cents(amount):
    return np.round(amount.astype(np.float64) * 100)
