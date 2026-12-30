from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.income.sd_tanf_countable_unearned_income import (
    exempt_interest,
    income_of_members_and_parents,
    yearly_cents,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_is_assistance_unit_member import (
    receives_ssi,
)
from policyengine_us.variables.gov.states.sd.dss.tanf.eligibility.sd_tanf_school_attendance import (
    SDTANFSchoolAttendance,
)


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def annual_cents(person, period, sources, gross):
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total = total + cents(person(source, period.this_year))
    # A person's entry for the month counts, $0 included. It must not replace
    # the source amounts of other people with the input array's default zeros.
    entered = yearly_cents(person(gross, period))
    return where(reported(person, gross, period), entered, total)


def enters_countable_amount(spm_unit, period):
    # The yearly sources can't show an amount that the unit itself enters.
    person = spm_unit.members
    entered = spm_unit.any(
        reported(person, "sd_tanf_countable_earned_income_person", period)
    )
    for name in (
        "sd_tanf_countable_earned_income",
        "sd_tanf_countable_unearned_income",
        "sd_tanf_countable_income",
    ):
        entered = entered | reported(spm_unit, name, period)
    return entered


def payment_income(spm_unit, period, parameters):
    # The stored monthly total is float32. Rebuild it in annual cents,
    # keeping hundredths of a cent through the percentage deduction.
    person = spm_unit.members
    p = parameters(period)
    sources = p.gov.hhs.tanf.cash.income.sources
    deduction = p.gov.states.sd.dss.tanf.income.earned_income_disregard
    earned = annual_cents(person, period, sources.earned, "tanf_gross_earned_income")
    after_flat = max_(earned - deduction.flat_deduction * 100 * MONTHS_IN_YEAR, 0)
    counted = after_flat * (100 - np.rint(deduction.percentage * 100))
    age = person("age_in_month", period)
    attendance = person("sd_tanf_school_attendance", period)
    student = ((age < 18) & (attendance != SDTANFSchoolAttendance.BELOW_HALF_TIME)) | (
        (age < 19) & (attendance == SDTANFSchoolAttendance.FULL_TIME_SECONDARY)
    )
    exempt = student & person("sd_tanf_meets_child_dependency_conditions", period)
    earned_counted = where(exempt, 0, counted)

    unearned = annual_cents(
        person, period, sources.unearned, "tanf_gross_unearned_income"
    )
    unearned = unearned - cents(person("child_support_received", period.this_year))
    # Interest spread over other months leaves fractions of a cent, which count.
    unearned = unearned - exempt_interest(person, period) * MONTHS_IN_YEAR * 100
    income = income_of_members_and_parents(
        spm_unit, period, earned_counted + unearned * 100
    )

    received = max_(cents(person("sd_tanf_child_support_received", period)), 0)
    paid = max_(cents(person("sd_tanf_child_support_paid", period)), 0)
    deductible = person("sd_tanf_is_assistance_unit_member", period) & ~receives_ssi(
        person, period
    )
    support = spm_unit.sum(received - where(deductible, paid, 0))
    scale = MONTHS_IN_YEAR * 10_000
    # Rounding far below a cent keeps whole dollars whole.
    return np.round(max_(income + support * MONTHS_IN_YEAR * 100, 0), 3) / scale


class sd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = "https://sdlegislature.gov/Rules/Administrative/67:10:05:02"
    defined_for = "sd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("sd_tanf_payment_standard", period)
        countable_income = spm_unit("sd_tanf_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2009_12_21(spm_unit, period, parameters):
        standard = spm_unit("sd_tanf_payment_standard", period).astype(np.float64)
        income = spm_unit("sd_tanf_countable_income", period).astype(np.float64)
        # Before the federal income lists begin, only an entered total is available.
        if period.start >= instant("2010-07-01"):
            income = where(
                enters_countable_amount(spm_unit, period),
                income,
                payment_income(spm_unit, period, parameters),
            )
        minimum = parameters(
            period
        ).gov.states.sd.dss.tanf.payment_standard.minimum_payment
        payment = np.floor(min_(max_(standard - income, 0), standard))
        return where(payment >= minimum, payment, 0)
