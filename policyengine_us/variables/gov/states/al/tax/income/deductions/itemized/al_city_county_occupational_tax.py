from policyengine_us.model_api import *


class al_city_county_occupational_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama city, county, and occupational tax"
    documentation = (
        "City, county, and occupational taxes withheld from the wages of the "
        "filer and spouse, as reported on their Forms W-2 (Alabama Schedule A, "
        "line 8). Leave out a dependent's. It counts in Alabama's itemized "
        "deductions and, as a tax paid, in the household's local taxes. "
        "The federal deduction for state and local taxes reads "
        "local_income_tax, which Alabama's deduction does not read."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = (
        # Code of Alabama 40-18-15(a)(3)b, as printed in Act HB527 of 2026
        "https://alison.legislature.state.al.us/files/pdf/SearchableInstruments/2026RS/HB527-enr.pdf#page=3",
        # Ala. Admin. Code r. 810-3-15-.04(2)
        "https://admincode.legislature.state.al.us/api/chapter/810-3-15",
        # 2025 Form 40 booklet, Schedule A, line 8
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=19",
        # 2021 Form 40 booklet, Schedule A, line 8
        "https://www.revenue.alabama.gov/wp-content/uploads/2022/06/21f40bk.pdf#page=19",
    )
