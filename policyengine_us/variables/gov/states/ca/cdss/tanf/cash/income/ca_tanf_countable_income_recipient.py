from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_maximum_payment import (
    is_set_directly,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_earned_income_person import (
    full_time_pupils,
)


def months_that_count(spm_unit, year, parameters):
    """Each member's share of the year in which earnings aren't exempt."""
    months = year.get_subperiods(MONTH)
    person = spm_unit.members
    exempt = [full_time_pupils(person, month, parameters)[0] for month in months]
    return 1 - np.mean(exempt, axis=0)


def yearly_income(spm_unit, period, sources, total, *parts, pension=None, share=1):
    """The assistance unit's income for the year, to the cent.

    One cent can decide a whole dollar of the grant, and adding in single
    precision can lose it. So each member's amounts are rounded to the cent and
    added in double precision. ``total`` is the variable that holds the family's
    total, and ``parts`` are the variables that it adds. If someone entered one of
    them, or a reform changed one, the total counts as it is. ``share`` is the part
    of each member's year that counts.
    """
    if any(is_set_directly(spm_unit, period, name) for name in (total, *parts)):
        return np.round(spm_unit(total, period).astype(float), 2)
    person = spm_unit.members
    # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is excluded
    # from the AU (MPP 82-832.1(d)), is not counted.
    is_member = person("ca_tanf_is_assistance_unit_member", period)
    amounts = sum(
        np.round(add(person, period, [source]).astype(float), 2) for source in sources
    )
    if pension is not None:
        # Match ca_tanf_other_unearned_income, retaining cents and leaving
        # directly entered totals above untouched.
        include = ~person.spm_unit("ca_tanf_has_other_adult", period)
        amounts = amounts + where(
            include, np.round(add(person, period, pension).astype(float), 2), 0
        )
    return np.round(spm_unit.sum(amounts * is_member * share), 2)


def recipient_income(spm_unit, period, p, earned):
    """Apply the yearly disregards to annual or annualized earnings."""
    db_unearned = yearly_income(
        spm_unit, period, p.sources.db_unearned, "ca_tanf_db_unearned_income"
    )
    other_unearned = yearly_income(
        spm_unit,
        period,
        p.sources.other_unearned,
        "ca_tanf_other_unearned_income",
        pension=p.sources.pension,
    )

    # Flat exclusion only applies to disability-based unearned income and earned income.
    disregards = p.disregards.recipient
    flat = disregards.flat * MONTHS_IN_YEAR
    countable_db_unearned = max_(db_unearned - flat, 0)
    remaining_flat_exclusion = max_(flat - db_unearned, 0)
    countable_earned = max_(earned - remaining_flat_exclusion, 0) * (
        1 - disregards.percentage
    )

    return countable_earned + countable_db_unearned + other_unearned


class ca_tanf_countable_income_recipient(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs countable income for payment computation"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/earned-income-disregards.html"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income
        earned = yearly_income(
            spm_unit,
            period,
            p.sources.earned,
            "ca_tanf_earned_income",
            "ca_tanf_earned_income_person",
            share=months_that_count(spm_unit, period, parameters),
        )
        return recipient_income(spm_unit, period, p, earned)
