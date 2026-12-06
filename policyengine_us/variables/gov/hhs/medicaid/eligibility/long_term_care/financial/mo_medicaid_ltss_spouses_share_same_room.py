from policyengine_us.model_api import *


class mo_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Missouri dual-institutionalized spouses share the same room"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a Missouri marital unit are "
        "institutionalized and share the same room in the same medical "
        "institution, enabling Missouri couple resource pooling ($12,591.00 "
        "in FY 2027) under federal Medicaid institutional deeming rules "
        "(42 C.F.R. § 435.602(a)(2)(iv), 42 U.S.C. § 1382c(f)(1), CMS MACPro "
        "Non-MAGI Methodologies IG p. 5) governing over broader manual language "
        "in MO DSS Appendix K p. 4. Spouses in separate facilities or separate "
        "rooms are tested individually against the $6,295.50 limit."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602",
        "https://www.medicaid.gov/resources-for-states/downloads/macpro-ig-non-magi-methodologies.pdf#page=5",
        "https://dssmanuals.mo.gov/wp-content/uploads/2018/10/appendix_k.pdf#page=4",
    )

    def formula(marital_unit, period, parameters):
        return False
