from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_disabled import (
    va_eap_october,
)


class va_eap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Virginia EAP countable income"
    documentation = (
        "Annual gross earned and unearned income of all household members, including "
        "members who are not citizens or qualified aliens, less $50 a month for each "
        "elderly or disabled member and less each member's out-of-pocket Medicare Part "
        "A and Part B premiums. Manual exemption 15 (Complete_Manual.pdf#page=30) exempts "
        "'Medicare Premiums when deducted from Social Security or Railroad Retirement "
        "checks or when the household member is responsible for payment of the "
        "premium' and has them deducted from gross income; Part D has no premium "
        "variable and is not deducted. Earned income of members under 18 is exempt. "
        "Each earned and unearned source is floored at zero, so a business or rental "
        "loss does not offset other income. Annual amounts stand for twelve times the "
        "prior month's income. If va_eap_last_fall_known is true, last year's income "
        "and twelve times last October's SSI count, and each member's monthly total "
        "is rounded to whole dollars. Otherwise the benefit year's income stands in, "
        "with the same C.5.a rounding from fall 2021 (benefit year 2022). "
        "From benefit year 2017, complete va_eap_fuel_wages entries replace "
        "benefit-year wages with pay for the month before application. If a "
        "member's pay fell since, that member's other income and TANF count only "
        "above the pay that was lost, because C.5.a.3 leaves out anticipated "
        "income. "
        "This governs both the 22VAC40-680-20 income test "
        "and -30 points, without changing the annual cooling proxy. "
        "The weekly and biweekly conversions, roomer and "
        "boarder profit rules and the other exemptions without an input are not "
        "modeled."
    )
    reference = (
        # PDF pages 28-31, 37-41, 52
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=28",
        # PDF pages 5-6
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=5",
    )
    defined_for = StateCode.VA

    def formula(spm_unit, period, parameters):
        disabled = spm_unit.members("va_eap_disabled", period)
        # C.5.a is dated June 2016, but the 150 percent income limit is dated
        # May 2021. Before then the limit was 130 percent of the guideline,
        # so benefit years up to 2021 keep the yearly sum.
        income = va_eap_income_after_deductions(
            spm_unit,
            period,
            parameters,
            disabled,
            round_monthly=period.last_year.start.year >= 2021,
        )
        if period.start.year >= 2017:
            complete, wages = _fuel_wages(spm_unit, period, parameters)
            if complete.any():
                reported_income = va_eap_income_after_deductions(
                    spm_unit,
                    period,
                    parameters,
                    disabled,
                    round_monthly=period.last_year.start.year >= 2021,
                    monthly_wages=wages,
                    before_benefit_year=True,
                )
                income = where(complete, reported_income, income)
        last_fall_known = spm_unit("va_eap_last_fall_known", period)
        if not last_fall_known.any():
            return income
        income_last_fall = va_eap_income_after_deductions(
            spm_unit,
            period,
            parameters,
            disabled,
            income_month=va_eap_october(period.last_year),
        )
        return where(last_fall_known, income_last_fall, income)


def _fuel_wages(spm_unit, period, parameters):
    """Pay reported for the month before the fuel application.

    It counts only if every member with wages in the benefit year who was an
    adult at the application, a year younger, has it.
    """
    person = spm_unit.members
    wages = person("va_eap_fuel_wages", period)
    p = parameters(period).gov.states.va.dss.eap.income
    adult = person("age", period) - 1 >= p.child_earnings_age_limit
    reported = adult & (wages >= 0)
    earns = adult & (person("employment_income", period) > 0)
    complete = spm_unit.any(reported) & ~spm_unit.any(earns & ~reported)
    return complete, wages


def _cents(amount):
    # Amounts are stored in 32 bits. Round each yearly amount to the cent in
    # 64 bits, so that a sum at a limit is exact.
    return np.round(np.asarray(amount, dtype=np.float64), 2)


def va_eap_income_after_deductions(
    spm_unit,
    period,
    parameters,
    disabled,
    income_month=None,
    as_stored=False,
    round_monthly=False,
    monthly_wages=None,
    before_benefit_year=False,
):
    # With income_month, that month's SSI and a twelfth of its year's other income
    # count, in whole dollars, times twelve. as_stored skips the rounding to cents.
    # before_benefit_year: monthly_wages are from the fall before the benefit year.
    cents = np.asarray if as_stored else _cents
    p = parameters(period).gov.states.va.dss.eap
    person = spm_unit.members
    age = person("age", period)
    year = period if income_month is None else income_month.this_year

    def received(source):
        # Manual C.5.a.1: "count regular income received in the calendar month
        # prior to the month of application". SSI is known by the month, the
        # other sources by the year.
        if monthly_wages is not None and source == "employment_income":
            return _cents(max_(monthly_wages, 0)) * MONTHS_IN_YEAR
        if income_month is not None and source == "ssi":
            return cents(person(source, income_month)) * MONTHS_IN_YEAR
        return max_(cents(person(source, year)), 0)

    # Manual C.5.a.3: gross earnings and self-employment profit count.
    earned = 0
    for source in p.income.sources.earned:
        earned = earned + received(source)
    # Exemption 20: "Earned income (regardless of amount) of dependent
    # children under 18 years of age".
    age_then = age - 1 if before_benefit_year else age
    adult = age_then >= p.income.child_earnings_age_limit
    adult_earned = where(adult, earned, 0)
    # C.5.a.3 counts income received and C.5.a.4.b lists rental property
    # among the self-employment profit determinations, so each unearned
    # source is floored like the earned sources: a rental loss does not
    # offset other income.
    unearned = 0
    for source in p.income.sources.unearned:
        # Reading the MONTH-defined ssi and va_ag over the year sums
        # their months.
        unearned = unearned + received(source)
    member_income = adult_earned + unearned
    lost_pay = 0
    if before_benefit_year:
        # Manual C.5.a.3: "Anticipated receipt of earned or unearned income will
        # not be used to determine eligibility." Jobless pay, a pension or TANF
        # can begin once pay has fallen, and the year's amounts don't say when.
        # So they count only above the pay that was lost.
        wages_then = where(adult, received("employment_income"), 0)
        wages_since = max_(cents(person("employment_income", period)), 0)
        lost = max_(wages_then - wages_since, 0)
        replaced = min_(member_income - wages_then, lost)
        member_income = member_income - replaced
        lost_pay = spm_unit.sum(lost - replaced)
    if income_month is not None or round_monthly:
        # Manual C.5.a: "Each household member's total monthly income is
        # rounded to the nearest dollar amount", and fifty cents round up.
        monthly_income = cents(member_income) / MONTHS_IN_YEAR
        member_income = np.floor(monthly_income + 0.5) * MONTHS_IN_YEAR
    # TANF the household receives: the take-up-gated aggregate, which
    # includes va_tanf.
    tanf = max_(cents(spm_unit("tanf", year)) - lost_pay, 0)
    gross_income = spm_unit.sum(member_income) + tanf
    # Manual B.6.b exemption 15 (Complete_Manual.pdf#page=30): "Medicare
    # Premiums when deducted from Social Security or Railroad Retirement
    # checks or when the household member is responsible for payment of
    # the premium. NOTE: This is not an automatic exemption and therefore
    # must be manually deducted from gross income." Plan Section 1.9 counts
    # SSA benefits "Excluding MediCare deduction". The Part A and Part B
    # premium variables are each member's out-of-pocket premiums, zero
    # when a Medicare Savings Program pays them or (for Part A) when Part A
    # is premium-free; no Part D premium variable exists.
    medicare_premiums = cents(
        add(
            spm_unit,
            year,
            ["medicare_part_a_premium", "medicare_part_b_premium"],
        )
    )
    # Manual B.6.c: "$50.00 per elderly or disabled individual is deducted
    # from the total gross income of the household ... If an individual is
    # both aged and disabled, only one $50 deduction will be given".
    disregard_members = spm_unit.sum((age >= p.age.elderly) | disabled)
    disregard = disregard_members * p.income.medical_disregard * MONTHS_IN_YEAR
    return max_(cents(gross_income - medicare_premiums - disregard), 0)
