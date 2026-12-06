from policyengine_us.model_api import *


class nm_medicaid_ltss_pre_sept_30_1989_institutionalization(Variable):
    value_type = bool
    entity = Person
    label = "New Mexico Medicaid LTSS continuous institutionalization began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags a New Mexico institutionalized spouse whose continuous period "
        "of institutionalization began strictly before September 30, 1989. "
        "Under 42 U.S.C. § 1396r-5(c)(1)(A) and 8.281.500.15(A)-(B) NMAC, "
        "MCCA community spouse resource allowance rules apply to continuous "
        "periods beginning on or after September 30, 1989 (so a September 30, "
        "1989 start represented in month 1989-09 stays in the modern MCCA "
        "regime unless this flag is set), while pre-September 30, 1989 stays "
        "receive $0 CSRA and apply the strict less-than-$2,000 continuing "
        "resource standard under 8.281.500.15(A)(1)(d) NMAC."
    )
    reference = (
        "https://uscode.house.gov/us/usc/119-124/t42/s1396r-5/",
        "https://srca.nm.gov/parts/title08/08.281.0500.html",
    )
