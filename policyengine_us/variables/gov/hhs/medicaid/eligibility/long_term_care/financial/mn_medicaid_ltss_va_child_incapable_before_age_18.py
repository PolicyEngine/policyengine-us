from policyengine_us.model_api import *


class mn_medicaid_ltss_va_child_incapable_before_age_18(Variable):
    value_type = bool
    entity = Person
    label = (
        "Minnesota Medicaid LTSS VA child permanently incapable of "
        "self-support before age 18"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when an unmarried adult child (age 18 or older) became "
        "permanently incapable of self-support before attaining age 18 "
        "under 38 U.S.C. § 101(4)(A)(ii), disqualifying a linked veteran "
        "parent from Minnesota's improved VA pension allowance under "
        "Minn. Stat. § 256B.0575, subd. 1(a)(1) (including the full "
        "unreduced improved VA pension deduction in an ICF/IID or "
        "Medicaid-certified state Veterans Home receiving VA per diem "
        "outside 38 U.S.C. § 5503(d)'s nursing-facility $90 cap). "
        "Month-scoped (resets to False in unspecified months)."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t38/s101/",
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
