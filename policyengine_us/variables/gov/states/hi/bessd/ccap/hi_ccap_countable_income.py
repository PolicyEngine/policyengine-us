from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_family_unit_member import (
    family_members,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_minor_school_attendance import (
    HICCAPMinorSchoolAttendance,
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
        # HAR 17-798.3-11(8) (17-798.2-11(8) before August 6, 2021): exclude
        # the earnings of minor household members who are at least half-time
        # students. is_full_time_student is the available proxy for a
        # minor's at-least-half-time enrollment.
        person = spm_unit.members
        is_minor_student = (
            person("age", period.this_year) < p.age.minor_age_limit
        ) & person("is_full_time_student", period.this_year)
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
        return annual_income_cents(spm_unit, period, parameters) / (
            100 * MONTHS_IN_YEAR
        )


def minor_student(person, year, p):
    """Children under 18 who study at least half time.

    HAR 17-798.3-11(8), in force since August 6, 2021. An answer
    for the child decides. Without one, the general student entries do.
    """
    attendance = person("hi_ccap_minor_school_attendance", year)
    student = where(
        attendance == HICCAPMinorSchoolAttendance.NOT_STATED,
        person("is_full_time_student", year)
        | person("is_part_time_college_student", year),
        attendance == HICCAPMinorSchoolAttendance.AT_LEAST_HALF_TIME,
    )
    return (person("age", year) < p.age.minor_age_limit) & student


def within_monthly_limit(annual_cents, monthly_limit):
    ceiling = np.floor(monthly_limit.astype(np.float64) * MONTHS_IN_YEAR * 100)
    return annual_cents <= ceiling


def annual_income_cents(spm_unit, period, parameters):
    # Preserve direct monthly inputs. For calculated income, compare before
    # Core stores the monthly result in single precision.
    if has_input_for_period(spm_unit.simulation, "hi_ccap_countable_income", period):
        monthly = spm_unit("hi_ccap_countable_income", period).astype(np.float64)
        return np.rint(monthly * 100) * MONTHS_IN_YEAR

    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.hi.bessd.ccap
    # HAR 17-798.3-10(a) counts the income of the people in the family size.
    family_member = family_members(person, year, parameters)
    student = minor_student(person, year, p)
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
            cents = where(student, 0, cents)
        income += spm_unit.sum(where(family_member, cents, 0))
    return income
