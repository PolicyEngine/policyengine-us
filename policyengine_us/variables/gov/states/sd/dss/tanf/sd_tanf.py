from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.income.sd_tanf_countable_unearned_income import (
    income_of_members_and_parents,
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
    # A monthly gross input in one home must not replace the source amounts
    # of people in other homes with the input array's default zeros.
    if period in person.get_holder(gross).get_input_periods(
        person.simulation.branch_name
    ):
        entered = person(gross, period)
        return where(entered != 0, cents(entered) * MONTHS_IN_YEAR, total)
    return total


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
    interest = cents(person("interest_income", period.this_year))
    non_trust = cents(person("sd_tanf_non_trust_interest", period)) * MONTHS_IN_YEAR
    unearned = unearned - cents(person("child_support_received", period.this_year))
    unearned = unearned - min_(max_(interest, 0), max_(non_trust, 0))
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
    return max_(income + support * MONTHS_IN_YEAR * 100, 0) / scale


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
            calculated = payment_income(spm_unit, period, parameters)
            holder = spm_unit.get_holder("sd_tanf_countable_income")
            if period in holder.get_input_periods(spm_unit.simulation.branch_name):
                calculated = where(income != 0, income, calculated)
            income = calculated
        minimum = parameters(
            period
        ).gov.states.sd.dss.tanf.payment_standard.minimum_payment
        payment = np.floor(min_(max_(standard - income, 0), standard))
        return where(payment >= minimum, payment, 0)
