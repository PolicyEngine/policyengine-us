from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.oh.dcy.ccap.eligibility.oh_ccap_fpg import (
    outside_family,
)


class oh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-02",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-03_20220227.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-03_20260801.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.dcy.ccap.income
        person = spm_unit.members
        outside = outside_family(spm_unit, period, parameters)
        receives_ssi = person("ssi", period) > 0
        is_excluded_minor_student = (
            (person("age", period.this_year) < p.countable_income.minor_age_limit)
            & person("is_full_time_student", period.this_year)
            & ~person("is_parent", period.this_year)
        )
        exclude_earnings = receives_ssi | is_excluded_minor_student
        # Under (F)(2) of both rules, each expense represents the amount
        # paid, up to the amount ordered by the court. (J)(2)-(3) drop the
        # cents of income, not of a payment. So the exact payment comes off
        # the payer's own amounts before their cents drop.
        support = add(
            person, period, ["child_support_expense", "alimony_expense"]
        ).astype(np.float64)
        support = where(outside, 0, support)
        # OAC 5180:6-1-03(J)(2)-(3): drop cents from each ordinary
        # monthly amount before adding sources or household members.
        earned = p.countable_income.earned_sources
        businesses = [
            source for source in earned if source in p.countable_income.net_loss_sources
        ]
        ordinary_sources = [
            source for source in p.countable_income.sources if source not in businesses
        ]
        monthly = 0
        for source in ordinary_sources:
            # Ohio Works First assistance is already a family amount.
            per_person = source != "oh_ccap_owf_basic_assistance"
            amount = person(source, period) if per_person else spm_unit(source, period)
            amount = amount.astype(np.float64)
            if source == "employment_income":
                amount = monthly_wages(person, period, p.pay_frequency_factor, amount)
            if source in p.countable_income.net_loss_sources:
                amount = max_(amount, 0)
            if source in earned:
                amount = where(exclude_earnings, 0, amount)
            if per_person:
                amount = where(outside, 0, amount)
                paid = min_(max_(amount, 0), support)
                support = support - paid
                dollars = spm_unit.sum(drop_cents(amount - paid, amount))
            else:
                dollars = drop_cents(amount, amount)
            monthly = monthly + dollars
        # Our reading of (M)(2)(b) keeps exact twelfths of annual business
        # and farm profit. Whether (J)(2) also applies remains open.
        # See candidate us-oh:pfcc-annual-profit-monthly-cents.
        profits = [max_(person(source, period), 0) for source in businesses]
        profit = spm_unit.sum(where(outside | exclude_earnings, 0, sum(profits)))
        # Support above the payer's own ordinary income comes off the
        # family's profit, then off its other income.
        support_left = spm_unit.sum(support)
        rest = max_(support_left - profit, 0)
        ordinary = drop_cents(monthly - rest, max_(monthly, support_left))
        # Support payments cannot reduce countable income below zero.
        return max_(ordinary + max_(profit - support_left, 0), 0)


def monthly_wages(person, period, factors, twelfth):
    # (J)(3) of both rules: a paycheck received weekly, biweekly or
    # semimonthly loses its cents, then becomes a monthly amount. The caller
    # drops the cents again. Without an entry the wages stay a twelfth of the
    # year.
    year = period.this_year
    frequency = person("oh_ccap_employment_pay_frequency", year)
    types = frequency.possible_values
    cents = np.round(person("employment_income", year).astype(np.float64) * 100)
    wages = twelfth
    for pay_type, paychecks, factor in (
        (types.WEEKLY, WEEKS_IN_YEAR, factors.WEEKLY),
        (types.BIWEEKLY, WEEKS_IN_YEAR / 2, factors.BIWEEKLY),
        (types.SEMIMONTHLY, MONTHS_IN_YEAR * 2, factors.SEMIMONTHLY),
    ):
        paycheck = np.floor(cents / (100 * paychecks))
        # Multiply whole numbers, so that $1,000 x 4.3 is exactly $4,300.
        converted = paycheck * np.round(factor * 100) / 100
        wages = where(frequency == pay_type, converted, wages)
    return wages


def drop_cents(amount, stored):
    # Restore whole dollars within two float32 steps of the stored amount.
    # Apply the half-cent cap in double precision so it cannot round upward.
    step = np.spacing(np.abs(stored).astype(np.float32))
    return np.sign(amount) * np.floor(np.abs(amount) + min_(2 * step, 0.005))
