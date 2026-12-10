from policyengine_us.model_api import *


class VirginiaMedicaidLocalityGroup(Enum):
    GROUP_I = "Group I"
    GROUP_II = "Group II"
    GROUP_III = "Group III"


class va_medicaid_ltss_locality_group(Variable):
    value_type = Enum
    possible_values = VirginiaMedicaidLocalityGroup
    default_value = VirginiaMedicaidLocalityGroup.GROUP_I
    entity = Person
    label = "Virginia Medicaid locality group"
    definition_period = MONTH
    documentation = (
        "Virginia Department of Medical Assistance Services (DMAS) locality "
        "grouping (Group I, Group II, or Group III) that sets each "
        "applicant's monthly Aged, Blind, and Disabled (ABD) Medically Needy "
        "income limit under Virginia Medical Assistance Eligibility Manual "
        "M1460.410, M1460.710, and M00 Income Charts p. 18 (2026 1-person "
        "monthly limits: Group I $410.05 Jan-Jun / $421.94 eff. Jul 1; "
        "Group II $473.14 / $485.58; Group III $615.08 / $631.26). Under "
        "DMAS M1460.410, an institutionalized applicant uses their last "
        "noninstitutional Virginia locality, or GROUP_III when admitted "
        "from out of state. Defaults to GROUP_I (the most conservative "
        "lowest threshold) when unspecified."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/5lhlc0uy/chapter-m00-appendix-income-charts-2026-07-01.pdf#page=20",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=169",
    )
