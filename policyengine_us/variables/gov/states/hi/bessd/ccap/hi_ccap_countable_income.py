from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    has_entry,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_family_unit_member import (
    family_members,
)


class hi_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii CCAP countable monthly income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.HI
    reference = (
        # HAR 17-798.3-10 (counted sources) and -11 (exclusions), eff.
        # 2021-08-06; "gross income" is defined in 17-798.3-2 as all
        # non-excluded earned and unearned income.
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=24",
        # Superseded HAR 17-798.2-10 and -11, with the same source list,
        # exclusions, and 17-798.2-2 definition.
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=19",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap
        # Hawaii counts monthly gross income, including Hawaii TANF, under
        # HAR 17-798.2-10(b) and its successor 17-798.3-10(b).
        gross = add(spm_unit, period, p.income.countable_income.sources)
        person = spm_unit.members
        is_minor_student = minor_students(person, period, p)
        minor_student_earnings = spm_unit.sum(
            is_minor_student
            * (
                person("employment_income", period)
                + person("self_employment_income", period)
                + person("sstb_self_employment_income", period)
            )
        )
        return gross - minor_student_earnings

    def formula_2021_08_06(spm_unit, period, parameters):
        return monthly_income(spm_unit, period, parameters)


def monthly_income(spm_unit, period, parameters):
    """Monthly dollars from the same annual cents used for eligibility."""
    return annual_income_cents(spm_unit, period, parameters) / (100 * MONTHS_IN_YEAR)


def minor_students(person, period, p):
    # HAR 17-798.2-11(8) and 17-798.3-11(8) exclude earnings at half time.
    year = period.this_year
    name = "hi_ccap_is_at_least_half_time_student"
    # A monthly false overrides inferred schooling and part-time college.
    # Explicit full-time enrollment independently establishes attendance.
    full_time = full_time_student(person, period)
    student = where(
        has_entry(person, name, period),
        person(name, period)
        | (has_entry(person, "is_full_time_student", year) & full_time),
        full_time | person("is_part_time_college_student", year),
    )
    return (person("age", year) < p.age.minor_age_limit) & student


def within_monthly_limit(annual_cents, monthly_limit):
    ceiling = np.floor(monthly_limit.astype(np.float64) * MONTHS_IN_YEAR * 100)
    return annual_cents <= ceiling


def charted(spm_unit, name, period):
    """Identify units whose chart sets this month's income, including zero."""
    simulation = spm_unit.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    homes = len(situation.get("spm_units", {})) or 1
    dates = (str(period), str(period.this_year))
    result = spm_unit.filled_array(False)
    for dimension in situation.get("axes") or []:
        for axis in dimension:
            if axis.get("name") == name and str(axis.get("period")) in dates:
                # Core repeats the original units in order at each chart point.
                result[axis.get("index", 0) :: homes] = True
    return result


def annual_income_cents(spm_unit, period, parameters):
    # Preserve direct monthly inputs. For calculated income, compare before
    # Core stores the monthly result in single precision. Core also stores zero
    # for a home without an entry once another home enters the month.
    name = "hi_ccap_countable_income"
    entered = has_entry(spm_unit, name, period, "spm_units")
    direct = np.zeros(spm_unit.count)
    if entered.any():
        monthly = spm_unit(name, period).astype(np.float64)
        # A chart can set zero without an individual entry. Omitted rows
        # also hold zero, so every nonzero amount was supplied.
        entered |= charted(spm_unit, name, period) | (monthly != 0)
        direct = np.rint(monthly * 100) * MONTHS_IN_YEAR
    if entered.all():
        return direct

    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.hi.bessd.ccap
    # HAR 17-798.3-10(a) counts the income of the people in the family size.
    family_member = family_members(person, year, parameters)
    minor_student = minor_students(person, period, p)
    tanf = spm_unit("hi_ccap_tanf_income", period).astype(np.float64)
    income = np.rint(tanf * 100) * MONTHS_IN_YEAR
    for source in p.income.countable_income.sources:
        if source == "hi_ccap_tanf_income":
            continue
        # SSI is monthly. Keep each annual source intact until rounded
        # to cents for each person, before aggregation or division.
        if source == "ssi":
            cents = (
                np.rint(person(source, period).astype(np.float64) * 100)
                * MONTHS_IN_YEAR
            )
        else:
            cents = np.rint(person(source, year).astype(np.float64) * 100)
        # HAR 17-798.3-11(8) excludes minor students' earnings.
        if source in (
            "employment_income",
            "self_employment_income",
            "sstb_self_employment_income",
        ):
            cents = where(minor_student, 0, cents)
        income += spm_unit.sum(where(family_member, cents, 0))
    return where(entered, direct, income)
