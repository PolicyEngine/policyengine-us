from policyengine_us.model_api import *


class MedicaidLTSSSetting(Enum):
    INSTITUTIONAL = "Institutional"
    HCBS = "Home and community-based services"
    UNKNOWN = "Unknown"
    NONE = "None"


class medicaid_ltss_setting(Variable):
    value_type = Enum
    possible_values = MedicaidLTSSSetting
    default_value = MedicaidLTSSSetting.UNKNOWN
    entity = Person
    label = "Medicaid LTSS setting"
    definition_period = MONTH
    documentation = (
        "Explicit setting input for the opt-in Medicaid LTSS financial "
        "threshold screen. INSTITUTIONAL means residence in a nursing "
        "facility or other medical institution satisfying the federal "
        "30-consecutive-day institutionalization requirement in 42 CFR "
        "435.236 and 435.622(c). State timing "
        "nuances—such as certified stays expected to reach 30 days, early "
        "death before day 30, admission presumptions, and post-day-one "
        "hospital interruptions in Georgia § 2235, Indiana 405 IAC "
        "2-1.1-5(g) and Medicaid PM 3400 p. 31 (where state expected-stay "
        "and early-death deeming diverge from federal 42 CFR 435.622(c); "
        "see us-in:medicaid-ltss-30-day-early-death-and-expected-stay), "
        "Idaho IDAPA 16.03.05.735.03, Tennessee short-stay hospice/death "
        "exceptions, and New Mexico early transfer/death exceptions "
        "(N.M. Admin. Code § 8.281.500.18; stays under 30 days using the "
        "lower 100% SSI-FBR route are unmodeled)—are adjudicated outside "
        "this screen "
        "and assumed resolved under the governing standard by the caller "
        "when supplying INSTITUTIONAL; "
        "Delaware applies its 250% standard only to nursing facility "
        "residents, so a hospitalized Delaware applicant falls outside the "
        "modeled setting (DSSM 20100.2.2); Maryland institutional budgeting "
        "under COMAR 10.09.24.10A requires residence in a medical institution "
        "for a full calendar month (a 30-day stay spanning partial months "
        "does not qualify); Kansas Medical KEESM § 8113 distinguishes "
        "temporary stays (expected not to exceed the month of entry plus "
        "two full calendar months, using independent-living budgeting "
        "outside this screen) from long-term care stays (exceeding that "
        "window, or lasting at least 30 consecutive days for qualifying "
        "institutionalized spouses under § 8144 and children under age 18); "
        "for adults, long-term care policies generally apply beginning the "
        "month following the month of entry, with an exception when applying "
        "the spousal-impoverishment provisions of § 8144.2 is more "
        "beneficial (while children under age 18 begin in the month of "
        "entry). UNKNOWN is fail-closed. This "
        "input is independent of is_in_medicaid_facility and does not "
        "establish institutional level of care, functional eligibility, "
        "service authorization, or receipt of services."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://www.law.cornell.edu/cfr/text/42/435.622",
        "https://www.law.cornell.edu/cfr/text/42/435.217",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
    )
