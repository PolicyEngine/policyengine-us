from policyengine_us.model_api import *


class md_minimum_filing_level(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland minimum filing level"
    unit = USD
    documentation = (
        "The Maryland gross income at which a resident must file a Maryland "
        "income tax return, by filing status and age."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-805&enactments=false",
        # Instruction 1, Minimum Filing Levels Tables 1 and 2, for 2025 back
        # to 2021.
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=9",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2024/Resident-Booklet.pdf#page=9",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2023/Resident-Booklet.pdf#page=8",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2022.pdf#page=7",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=7",
    )

    def formula(tax_unit, period, parameters):
        # § 10-805 uses "the amount specified in § 6012(a) of the Internal
        # Revenue Code". The Comptroller's tables equal the federal basic
        # standard deduction, plus one additional amount for each spouse aged
        # 65 or over. Blindness adds nothing. A dependent filer has the full
        # single level, not the limited federal standard deduction. § 6012(a)
        # also counts the exemption amount, which is zero from 2018.
        p = parameters(period).gov.irs.deductions.standard
        filing_status = tax_unit("filing_status", period)
        aged_count = tax_unit("aged_head", period).astype(int) + tax_unit(
            "aged_spouse", period
        ).astype(int)
        # § 6012(a) makes a married person filing separately file at any
        # income. The Comptroller's tables give that person the single level
        # instead, with nothing more at 65 or over. Years without a published
        # table keep that treatment.
        separate = filing_status == filing_status.possible_values.SEPARATE
        age_addition = where(
            separate, 0, aged_count * p.aged_or_blind.amount[filing_status]
        )
        return p.amount[filing_status] + age_addition
