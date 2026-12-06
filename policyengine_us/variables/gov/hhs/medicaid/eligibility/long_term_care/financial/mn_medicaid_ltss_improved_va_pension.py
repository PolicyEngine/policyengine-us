from policyengine_us.model_api import *


class mn_medicaid_ltss_improved_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS improved veterans pension income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly improved veterans pension income received by a single "
        "Minnesota institutional resident with no spouse or 38 U.S.C. "
        "§ 101(4)(A) dependent child. Under Minn. Stat. § 256B.0575 "
        "subd. 1(a)(1), the deduction is receipt-based (not restricted to "
        "ICF/IID or state Veterans Homes): it allows deducting the greater of "
        "the standard personal needs allowance (including statutory garnished "
        "support increases under Minn. Stat. § 256B.35 subd. 1(c)-(d)) or the "
        "improved veterans pension amount received (with federal Medicaid "
        "nursing-facility reduction governed by 38 C.F.R. § 3.551(i) and "
        "effective-date timing by 38 C.F.R. § 3.501(i)(6) for veterans and "
        "38 C.F.R. § 3.502(f) for surviving spouses). Month-scoped "
        "(resets to 0 in other months)."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title38-vol1/xhtml/CFR-2025-title38-vol1-sec3-551.html",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title38-vol1/xhtml/CFR-2025-title38-vol1-sec3-501.html",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title38-vol1/xhtml/CFR-2025-title38-vol1-sec3-502.html",
    )

    def formula(person, period, parameters):
        # Month-scoped so an improved VA pension input in one month does not
        # carry forward into a later month with a different income mix.
        return 0
