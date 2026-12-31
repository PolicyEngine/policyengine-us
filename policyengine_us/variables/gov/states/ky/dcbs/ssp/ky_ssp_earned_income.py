from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


class ky_ssp_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # Volume IVA MS 2180 C, 2410 A.1.b.ii and 2450 B.4, C.7–C.8.
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=171",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=183",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=188",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=187",
    )
    documentation = (
        "Kentucky counts wages before payroll deductions under Volume IVA "
        "MS 2180 C and 2410 A.1.b.ii. 921 KAR 2:015 section 8(1) incorporates "
        "medically needy policy. Volume IVA MS 2450 B.4 measures business "
        "profit; C.7 lists allowable deductions; C.8(b) forbids transferring "
        "a loss between businesses. PolicyEngine floors each "
        "business at zero, so its loss reduces neither another business's "
        "profit nor wages or a spouse's earnings. This departs from SSI's "
        "loss offsets under POMS SI 00820.210 A.2 and B.2.b-c. Inputs may "
        "already aggregate multiple businesses; their separate profits and "
        "Kentucky-specific expense adjustments are not exposed."
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.income.sources.self_employment
        wages = max_(person("employment_income", period), 0)
        # Volume IVA MS 2450 B.4, C.7–C.8 (pp. 187–188). Count profit,
        # without transferring losses to other businesses or other income.
        earned = wages
        for source in sources:
            earned = earned + max_(person(source, period), 0)
        supplied = annual_input(person, period, "ssi_earned_income")
        if supplied is not None:
            # A total entered for a person without these sources stands.
            blank = person("employment_income", period) == 0
            for source in sources:
                blank = blank & (person(source, period) == 0)
            earned = where(blank, max_(supplied, 0), earned)
        return earned
