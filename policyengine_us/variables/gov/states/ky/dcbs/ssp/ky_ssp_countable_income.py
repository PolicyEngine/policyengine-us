from policyengine_us.model_api import *


def _ky_ssp_countable_earnings(earnings, period, parameters):
    # OMVOLV MS 2000 C: "the $65 and ½ the remainder deduction from earned
    # income."
    p = parameters(period).gov.ssa.ssi.income.exclusions
    return max_(earnings - p.earned, 0) * (1 - p.earned_share)


class ky_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP countable income"
    documentation = (
        "A spouse in a personal care home, a family care home or community "
        "integration counts their own income. Other spouses who are both aged, "
        "blind or disabled each count half of the couple's income."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # 921 KAR 2:015 §8(8): "The SSI twenty (20) dollar general exclusion
        # shall not be an allowable deduction from income."
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # OMVOLV MS 2000 C: "The $20 general exclusion from unearned income and
        # deductions for medical expenses are not allowed in State
        # Supplementation."
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=40",
        # OMVOLV MS 2400 C-E and G: "Consider only the income of the
        # individual."
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=52",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=53",
    )

    def formula(person, period, parameters):
        # Mirror ssi_countable_income but skip the $20 general exclusion per
        # §8(8). The $65 earned exclusion and 50% earned share still apply.
        both_eligible = person("ssi_couple_computation_applies", period)
        # MS 2400 C-E and G count a spouse's own income in a PCH, an FCH or CIS.
        # MS 2400 A combines the income of a caretaker couple.
        category = person("ky_ssp_category", period)
        categories = category.possible_values
        own_budget = (
            both_eligible
            & (category != categories.CARETAKER)
            & (category != categories.NONE)
        )
        earned = max_(
            where(
                own_budget,
                person("ssi_earned_income", period),
                person("ssi_marital_earned_income", period),
            )
            - person("ssi_blind_or_disabled_working_student_exclusion", period),
            0,
        )
        # SSI sets one in-kind amount for the couple. Each spouse counts half.
        in_kind = person("ssi_in_kind_support_and_maintenance_monthly", period)
        unearned = where(
            own_budget,
            person("ssi_unearned_income", period) + in_kind / 2,
            person("ssi_marital_unearned_income", period) + in_kind,
        ) + person("ssi_unearned_income_deemed_from_ineligible_parent_monthly", period)
        personal_countable = unearned + _ky_ssp_countable_earnings(
            earned, period, parameters
        )

        spousal_deemed = person(
            "ssi_income_deemed_from_ineligible_spouse_monthly", period
        )
        # NOTE: ssi_countable_income now zeroes only people who are not aged,
        # blind or disabled. This keeps SSI's eligibility gate, which changes
        # nothing because KY SSP requires is_ssi_eligible.
        is_eligible = person("is_ssi_eligible_individual", period.this_year) | person(
            "is_ssi_eligible_spouse", period.this_year
        )
        return where(
            ~is_eligible,
            0,
            where(
                both_eligible & ~own_budget,
                personal_countable / 2,
                personal_countable + spousal_deemed,
            ),
        )
