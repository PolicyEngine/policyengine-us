from policyengine_us.model_api import *


def meets_nc_service_or_medical_test(person, period, parameters):
    """Whether a retired member's own record meets G.S. 105-153.5(b)(5a)a."""
    p = parameters(period).gov.states.nc.tax.income.deductions.military_retirement
    # "Served at least 20 years in the uniformed services" or "Medically
    # retired under 10 U.S.C. Chapter 61".
    # NOTE: The model has no input for a chapter 61 disability retirement,
    # so the VA permanent and total rating stands in. It misses a member on
    # the temporary disability retired list (10 U.S.C. 1202).
    years = person("years_in_military", period)
    is_medically_retired = person("is_permanently_disabled_veteran", period)
    # Nobody who draws retired pay served zero years, so 0 means that the
    # years weren't entered. Retired pay itself needs 20 years or a medical
    # retirement, apart from early retirement programs, so the test counts as
    # met. Entered years below the minimum still decide.
    years_not_entered = (years == 0) & (person("military_retirement_pay", period) > 0)
    return is_medically_retired | (years >= p.minimum_years) | years_not_entered


class nc_military_retirement_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina military retirement deduction eligible"
    documentation = (
        "Enter your own years_in_military even if you receive early retired "
        "pay. Under G.S. 105-153.5(b)(5a)a., fewer than 20 years in the "
        "uniformed services means no deduction unless you retired medically "
        "under 10 U.S.C. Chapter 61. The model uses "
        "is_permanently_disabled_veteran as a proxy for medical retirement. "
        "With positive own retired pay, zero and omitted years both lead to "
        "presumed eligibility. Another person's years cannot establish yours. "
        "Enter survivor annuities separately in military_retirement_pay_survivors."
    )
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://www.ncdor.gov/2022-d-401-individual-income-tax-instructions/open#page=18",
        "https://law.justia.com/codes/north-carolina/chapter-105/article-4/section-105-153-5/",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_105/GS_105-153.5.html",
    )

    def formula(person, period, parameters):
        own_record = meets_nc_service_or_medical_test(person, period, parameters)
        # (5a)b.: the Survivor Benefit Plan beneficiary of such a member.
        survivor = person("nc_military_retirement_survivor_eligible", period)
        return own_record | survivor
