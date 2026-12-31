from policyengine_us.model_api import *


class in_civil_service_annuity_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana civil service annuity deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule 2 code 601. IC 6-3-2-3.7 requires the pension to be included "
        "in the filers’ federal adjusted gross income. If you support older "
        "adults, set tax_unit_role_input for everyone on the return: HEAD for "
        "yourself, SPOUSE if filing jointly and DEPENDENT for each adult you "
        "claim. Otherwise age ordering may treat an older adult as the filer. "
        "For each person, enter only Indiana state income tax withheld in "
        "in_withheld_income_tax. Include box 17 of Form W-2 and the state "
        "tax withheld from pensions during the year. Form WH-4P asks for it "
        "per payment. Leave out county tax "
        "withheld on wages and taxable pensions (box 19 of Form W-2 and the "
        "county portion on Form WH-4P) because the model calculates county tax. "
        "The estimate assumes no withholding on a deductible pension. "
        "Only the inherited portion qualifies for the surviving spouse age "
        "exception. Enter that portion in in_civil_service_survivor_annuity "
        "for the pension year. If widowed and under 62, enter zero for a "
        "pension entirely your own. A blank assumes the full pension was "
        "inherited. The pension amount alone identifies neither inheritance "
        "nor a withholding election."
    )
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-3.7",
        # 2025 and 2026 booklets, PDF pages 19-20
        "https://forms.in.gov/Download.aspx?id=16915#page=19",
        "https://forms.in.gov/Download.aspx?id=17336#page=19",
    )
    defined_for = StateCode.IN

    adds = ["in_civil_service_annuity_deduction_person"]
