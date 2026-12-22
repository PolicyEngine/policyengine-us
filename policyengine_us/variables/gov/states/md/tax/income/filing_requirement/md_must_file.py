from policyengine_us.model_api import *


class md_must_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Must file a Maryland income tax return"
    documentation = (
        "Whether Maryland gross income reaches the minimum filing level. "
        "Someone who does not have to file is not liable for State or county "
        "income tax, but may file to claim refundable credits. "
        "Self-employment does not change the level. The separate federal duty "
        "to file with $400 of net self-employment earnings is in IRC 6017, "
        "and Maryland law cites only IRC 6012(a)."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-805&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-809&enactments=false",
        # Instruction 1, step e.
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=10",
    )

    def formula(tax_unit, period, parameters):
        # Instruction 1: "You must file a Maryland return if your Maryland
        # gross income equals or exceeds the income levels".
        gross_income = tax_unit("md_gross_income", period)
        return gross_income >= tax_unit("md_minimum_filing_level", period)
