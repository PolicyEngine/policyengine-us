from policyengine_us.model_api import *


class nj_property_tax_relief(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey property tax relief benefits"
    unit = USD
    definition_period = YEAR
    documentation = "Combined New Jersey property tax relief, including Stay NJ and Senior Freeze/PTR relief under N.J.S.A. 54:4-8.67 et seq."
    reference = (
        "https://pub.njleg.state.nj.us/Bills/2022/PL23/75_.PDF#page=3",
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll?f=templates&fn=default.htm&vid=Publish:10.1048/Enu",
        "https://www.nj.gov/treasury/taxation/relief.shtml",
        "https://web.archive.org/web/20260710135754/https://www.nj.gov/treasury/taxation/staynj/calculation.shtml",
        # FY2026 Appropriations Act: ANCHOR for tax year 2024
        "https://pub.njleg.state.nj.us/Bills/2024/AL25/74_.PDF#page=281",
        # FY2025 Appropriations Act: ANCHOR for tax year 2021
        "https://pub.njleg.state.nj.us/Bills/2024/AL24/22_.PDF#page=277",
    )
    defined_for = StateCode.NJ

    # Starts with tax year 2024, the first Stay NJ year and the first ANCHOR
    # year after 2021 that an appropriations act funds (the FY2025 act covers
    # tax year 2021 and the FY2026 act tax year 2024).
    def formula_2024(tax_unit, period, parameters):
        return (
            tax_unit("nj_anchor", period)
            + tax_unit("nj_capped_senior_freeze", period)
            + tax_unit("nj_staynj", period)
        )
