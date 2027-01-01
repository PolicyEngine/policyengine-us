from policyengine_us.model_api import *


class md_other_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    documentation = (
        "Maryland other subtractions from federal adjusted gross income reported on "
        "Form 502SU / Form 502, Line 13 (Subtractions from income), entered as a positive amount. "
        "Do not include U.S. government interest, dependent care, pension, Social Security, "
        "two-income, hundred-year, military retirement, 529, or state tax refund subtractions, "
        "which PolicyEngine computes separately. A nonzero total overrides "
        "automatic code yy treatment. If this total contains only code yy, "
        "move it to the recipient's md_eligible_unemployment_in_fagi."
    )
    reference = "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=16"


class md_eligible_unemployment_in_fagi(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Maryland code yy eligible unemployment in federal AGI"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    documentation = (
        "Enter only this recipient's qualifying 2020 or 2021 benefits from "
        "Maryland, Pennsylvania, Virginia, West Virginia or D.C. included in "
        "federal AGI after any federal exclusion. Leave blank or zero if the "
        "paying program is unknown."
    )
    reference = "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=18"


class md_unemployment_subtraction_amount(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Maryland unemployment subtraction by recipient"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2021RS/chapters_noln/Ch_39_sb0496T.pdf#page=6",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=18",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.tax.income.agi.subtractions
        status = person.tax_unit("filing_status", period)
        limit = p.unemployment_limit[status]
        agi = person.tax_unit("adjusted_gross_income", period)
        manual = person.tax_unit("md_other_subtractions", period)
        eligible = (
            person("is_tax_unit_head_or_spouse", period)
            & (manual == 0)
            & (limit > 0)
            & (np.round(agi.astype(np.float64), 2) <= limit)
        )
        entered = person("md_eligible_unemployment_in_fagi", period)
        taxable = person("taxable_unemployment_compensation", period)
        # Recover cents on each annual amount before summing across recipients.
        amount = min_(np.round(entered, 2), np.round(taxable.astype(np.float64), 2))
        return where(eligible, max_(0, amount), 0)


class md_unemployment_subtraction(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Maryland unemployment subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=18"
    adds = ["md_unemployment_subtraction_amount"]
