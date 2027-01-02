from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    parent_roles,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_maximum_payment import (
    is_set_directly,
    monthly_maximum_payment,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_pregnant_person_only import (
    others_needs_count,
)

from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_countable_income_recipient import (
    months_that_count,
    recipient_income,
    yearly_income,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_earned_income_person import (
    earned_in_month,
)

HALF_CENTS_PER_DOLLAR = 200
ONE_CENT = 0.01


def drop_cents(annual_amount):
    """Monthly share of an annual amount, rounded down to a whole dollar.

    Half of the earnings count, so a yearly amount comes in half cents. Single
    precision keeps half cents apart up to $65,536 a year, and no family with
    a grant has that much. Whole half cents divide without a rounding error.
    """
    half_cents = np.rint(annual_amount.astype(float) * HALF_CENTS_PER_DOLLAR)
    return half_cents // (HALF_CENTS_PER_DOLLAR * MONTHS_IN_YEAR)


def monthly_income(spm_unit, period, parameters, annual_amount, has_other_adult):
    """MPP 44-315.316 uses earnings in the month anticipated."""
    year = period.this_year
    # Keep the existing rounding for another adult when using January's total.
    tolerance = max_(ONE_CENT, 4 * np.spacing(np.abs(annual_amount).astype(np.float32)))
    average = where(
        has_other_adult,
        np.floor((annual_amount + tolerance) / MONTHS_IN_YEAR),
        drop_cents(annual_amount),
    )
    if is_set_directly(spm_unit, year, "ca_tanf_earned_income") or is_set_directly(
        spm_unit, year, "ca_tanf_countable_income_recipient"
    ):
        return average

    person = spm_unit.members
    months = year.get_subperiods(MONTH)
    earnings = [
        spm_unit.sum(
            np.rint(earned_in_month(person, month, parameters).astype(float) * 100)
        )
        for month in months
    ]
    varies = np.ptp(earnings, axis=0) > 0
    p = parameters(period).gov.states.ca.cdss.tanf.cash.income
    january = parameters(year.first_month).gov.states.ca.cdss.tanf.cash.income
    changed = p.disregards.recipient.flat != january.disregards.recipient.flat
    recalculate = (varies & ~has_other_adult) | (changed & ~varies)
    if not recalculate.any():
        return average

    # Monthly entries are already in cents per person. For level yearly pay,
    # keep each source's annual cents instead of rounding a twelfth.
    earned = earnings[period.start.month - 1] * MONTHS_IN_YEAR / 100
    if changed and not is_set_directly(spm_unit, year, "ca_tanf_earned_income_person"):
        annual_earned = yearly_income(
            spm_unit,
            year,
            p.sources.earned,
            "ca_tanf_earned_income",
            share=months_that_count(spm_unit, year, parameters),
        )
        earned = where(varies, earned, annual_earned)
    amount = recipient_income(spm_unit, year, p, earned)
    return where(recalculate, drop_cents(amount), average)


class ca_tanf_grant_before_minimum(Variable):
    value_type = float
    entity = SPMUnit
    label = "CalWORKs grant before the minimum payment rule"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_tanf_eligible"
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=55",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx",
        "https://cdss.ca.gov/portals/9/Additional-Resources/Letters-and-Notices/ACLs/2026/26-66.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # MPP 44-315.32 takes the MAP of the payment month, and an increase
        # reaches every family in the month it takes effect (ACL 26-66). The
        # yearly variable is twelve times January's MAP, so add what the MAP has
        # risen since January. An amount that was entered, or that a reform
        # changed, applies evenly to each month.
        # The MAP of a unit that counts another adult is too high already. Leave out
        # the increase there and preserve the earlier income rounding tolerance.
        # Without a child the cap below settles who is in the AU.
        pregnant_only = spm_unit("ca_tanf_pregnant_person_only", year)
        has_other_adult = spm_unit("ca_tanf_has_other_adult", year) & ~pregnant_only
        maximum_payment = spm_unit("ca_tanf_maximum_payment", year) / MONTHS_IN_YEAR
        if not is_set_directly(spm_unit, year, "ca_tanf_maximum_payment"):
            january_maximum = monthly_maximum_payment(
                spm_unit, year.first_month, parameters
            )
            month_maximum = monthly_maximum_payment(spm_unit, period, parameters)
            increase = where(has_other_adult, 0, month_maximum - january_maximum)
            maximum_payment = maximum_payment + increase
        pregnancy_special_need = spm_unit("ca_tanf_pregnancy_special_need", period)
        # MPP 44-315.34 rounds net nonexempt income to the next lower dollar.
        annual_amount = spm_unit("ca_tanf_countable_income_recipient", year)
        countable_income = monthly_income(
            spm_unit, period, parameters, annual_amount, has_other_adult
        )
        # SSI/SSP recipients are excluded from the AU (MPP 82-832.1(d)), so
        # they are left out of both sides of the immigration proration.
        person = spm_unit.members
        is_member = person("ca_tanf_is_assistance_unit_member", year)
        immigration_eligible = person(
            "ca_tanf_immigration_status_eligible_person", year
        )
        eligible_members = spm_unit.sum(immigration_eligible & is_member)
        au_size = spm_unit("ca_tanf_assistance_unit_size", year)
        prorated_fraction = np.zeros_like(au_size, dtype=float)
        mask = au_size != 0
        prorated_fraction[mask] = eligible_members[mask] / au_size[mask]
        # Keep the share of MAP and income when the aided count is -1 or
        # the family MAP was supplied directly. The special need already
        # counts only eligible pregnant members (MPP 44-315.46).
        maximum_aid = prorated_fraction * maximum_payment + pregnancy_special_need
        benefit = max_(maximum_aid - prorated_fraction * countable_income, 0)
        # Cap the benefit at the MAP plus special needs for the AU
        # (MPP 44-315.38) so negative income cannot inflate it.
        grant = min_(benefit, maximum_aid)
        alone = pregnant_only & (au_size > 1)
        aided = spm_unit("ca_tanf_mixed_status_aided_members", year)
        mixed = aided >= 0
        if not np.any(alone | mixed) or is_set_directly(
            spm_unit, year, "ca_tanf_maximum_payment"
        ):
            return grant

        # Without a child the pregnant person forms an AU of one (MPP 82-836.1).
        # Pay the lesser of the family grant and the AU cap (MPP 44-315.35-.38).
        # If nobody else's needs count, deduct income from her own maximum.
        needs_count = others_needs_count(spm_unit, year, parameters)
        one_person = monthly_maximum_payment(
            spm_unit, period, parameters, np.minimum(au_size, 1)
        )
        own_income = where(needs_count, 0, max_(countable_income, 0))
        limit = max_(one_person + pregnancy_special_need - own_income, 0)
        grant = where(alone, min_(grant, limit), grant)

        # MPP 44-315.35-.38 and 44-133.54, Example 2: compare the family's
        # MAP less income with the aided members' MAP, adding the special
        # need to both amounts. Without a child at home, the needs of an
        # excluded father count only if he has income (MPP 44-133.51 and .514).
        child, _, _, _ = parent_roles(person, year, parameters)
        left_out = spm_unit.sum(is_member & ~immigration_eligible)
        without_needs = left_out * ~(spm_unit.any(child) | needs_count)
        family_size = (au_size - without_needs).astype(int)
        family_maximum = monthly_maximum_payment(
            spm_unit, period, parameters, family_size
        )
        own_maximum = monthly_maximum_payment(spm_unit, period, parameters, aided)
        lesser = min_(
            family_maximum + pregnancy_special_need - countable_income,
            own_maximum + pregnancy_special_need,
        )
        lesser = where(aided > 0, max_(lesser, 0), 0)
        return where(mixed, lesser, grant)
