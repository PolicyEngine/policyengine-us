from policyengine_us.model_api import *


def in_cents(amount):
    """Return a stored amount in 64-bit precision, rounded to the nearest cent."""
    return np.round(amount.astype(np.float64), 2)


class in_eap_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Indiana EAP annual countable income"
    documentation = (
        "Income adds up in whole cents in every program year, before 2021 too. This holds "
        "for stored amounts up to $131,072: above that, 32 bits can lose a cent. The "
        "manual counts the income of the three months before the application, and the "
        "model takes a quarter of the year's income."
    )
    defined_for = StateCode.IN
    reference = (
        # Section 3.2 (page 23), Sections 6 and 6.1 (pages 47-57) and Section 6.2
        # (pages 57-61).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=47",
        # Section 3.2 (page 21), Sections 6 and 6.1 (pages 43-52) and Section 6.2
        # (pages 52-57).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=43",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].ihcda.eap
        person = spm_unit.members
        age = person("age", period)
        dependent = person("is_tax_unit_dependent", period)
        student = person("is_in_secondary_school", period) | (
            person("is_full_time_college_student", period)
            & (age <= p.income.student_age_limit)
        )
        counted = (age >= p.eligibility.adult_age) & ~(dependent & student)
        # Use annual inputs as an approximation to the annualized preceding three months.
        # Section 6.1 prefers paystub federal taxable gross when supplied; current wages
        # do not identify that paystub field. The manual asks for gross amounts:
        # Schedule C line 5, Schedule F line 9 and the Schedule E rent, partnership and
        # S corporation, estate and trust, and farm rental lines. The PY2027 manual
        # (page 47) also subtracts contract or hired labor, employee benefits, pension
        # plans and wages from the Schedule C and F lines. The existing
        # self-employment, farm and rental inputs are net approximations of those
        # amounts: gross inputs and separate business/work-expense adjustments are not
        # modeled. Each source is floored at zero, so a loss in one source cannot
        # offset other counted income. Amounts add up in whole cents, so that the sum
        # meets the income limits exactly.
        other = 0
        for source in p.income.sources:
            other = other + max_(in_cents(person(source, period)), 0)
        # Section 3.2 does not count the stipend that a live-in caregiver receives for
        # the care. The input marks the part of the wages that a Medicaid waiver pays for
        # the care of someone in the same home. Other stipends have no input. Where SPM
        # units stand alone the pay still counts: the caregiver and the person cared for
        # can be in two units, and each could then get a full award.
        separate = spm_unit("in_eap_separate_household", period)
        wages = max_(in_cents(person("employment_income", period)), 0)
        waiver_pay = in_cents(person("qualified_medicaid_waiver_payments", period))
        care_stipend = min_(max_(waiver_pay, 0), wages) * ~spm_unit.project(separate)
        other = (other - care_stipend) * counted
        # Child SSA benefits count despite the general under-18 exclusion. Section 6.1
        # (page 55) counts the Social Security check net of the Medicare Part B and
        # Part D premiums. medicare_part_b_premium is the Part B premium the person
        # pays: zero when not enrolled, and excluding the share a Medicare Savings
        # Program pays, which is not withheld from the check. The model has no Part D
        # premium variable, so that deduction, tax withholding, overpayment recovery
        # and garnishment are not modeled.
        premium = in_cents(person("medicare_part_b_premium", period))
        social_security = max_(in_cents(person("social_security", period)) - premium, 0)
        ssa = social_security + in_cents(person("ssi", period))
        # Actual support paid is deductible. Child support received, TANF, capital gains,
        # tax refunds, and educational assistance are excluded. Recurring versus lump-sum
        # receipts, royalties, protected employment, and specific VA/insurance exclusions
        # cannot all be distinguished from existing inputs.
        support = max_(in_cents(person("child_support_expense", period)), 0)
        # Section 3.2 counts a roommate's income as household income, so this adds up
        # the members of every SPM unit in the residence, except where the units stand
        # alone, as in in_eap_household_size.
        member = person("in_eap_household_member", period)
        amount = member * (other + ssa - support)
        income = where(separate, spm_unit.sum(amount), spm_unit.household.sum(amount))
        return max_(np.round(income, 2), 0)
