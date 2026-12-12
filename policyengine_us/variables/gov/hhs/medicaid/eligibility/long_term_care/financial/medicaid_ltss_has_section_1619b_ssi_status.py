from policyengine_us.model_api import *


class medicaid_ltss_has_section_1619b_ssi_status(Variable):
    value_type = bool
    entity = Person
    label = (
        "Medicaid LTSS applicant has Social Security Act § 1619(b) protected SSI status"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a working disabled or blind applicant "
        "has SSA-confirmed Social Security Act § 1619(b) (42 U.S.C. "
        "§ 1382h(b)) protected zero-cash SSI status, deeming them to be "
        "receiving SSI for Medicaid purposes (including Rhode Island "
        "210-RICR-40-15-1 § 1.5(B) & 210-RICR-50-00-6 § 6.4(C)(2)(a) "
        "Special Income LTSS eligibility without Medicare). A monthly "
        "formula resets this input to False in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/ssact/title16b/1619.htm",
        "https://rules.sos.ri.gov/regulations/part/210-40-15-1",
    )

    def formula(person, period, parameters):
        return False
