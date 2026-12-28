from policyengine_us.model_api import *


class agi_plus_section_911_931_933_exclusions(Variable):
    value_type = float
    entity = TaxUnit
    label = "AGI plus income excluded under sections 911, 931 and 933"
    unit = USD
    documentation = (
        "Adjusted gross income increased by any amount excluded from gross "
        "income under 26 U.S.C. 911 (foreign earned income and housing), "
        "931 (income from Guam, American Samoa or the Northern Mariana "
        "Islands) or 933 (income from Puerto Rico). This is the modified "
        "adjusted gross income of the child tax credit, the education "
        "credits, the saver's credit, the clean vehicle credits, the SALT "
        "cap phase-down and the senior, tip, overtime and car loan interest "
        "deductions. Income inputs are net of the section 911 amounts, so "
        "they are added back in full (Form 2555 lines 45 and 50, before the "
        "disallowed deductions the section 911(f) rate stacking subtracts); "
        "sections 931 and 933 are above-the-line deductions in this model, "
        "so adding them back reverses them."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#b-1",
        "https://uscode.house.gov/us/usc/t26/s25A/#d-2",
        "https://uscode.house.gov/us/usc/t26/s25B/#e",
        "https://uscode.house.gov/us/usc/t26/s25E/#b-3",
        "https://uscode.house.gov/us/usc/t26/s30D/#f-10-C",
        "https://uscode.house.gov/us/usc/t26/s151/#d-5-C",
        "https://uscode.house.gov/us/usc/t26/s163/#h-4-C",
        "https://uscode.house.gov/us/usc/t26/s164/#b-7-B",
        "https://uscode.house.gov/us/usc/t26/s224/#b-2-B",
        "https://uscode.house.gov/us/usc/t26/s225/#b-2-B",
    )

    def formula(tax_unit, period, parameters):
        exclusions = above_the_line(
            parameters, period, ["specified_possession_income", "puerto_rico_income"]
        )
        return add(
            tax_unit,
            period,
            ["adjusted_gross_income", "section_911_excluded_income", *exclusions],
        )
