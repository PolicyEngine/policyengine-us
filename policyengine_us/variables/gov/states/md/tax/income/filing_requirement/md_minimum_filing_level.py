from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.md.tax.income.credits.poverty_line.md_poverty_line_credit_income_level import (
    _earns_too_much,
)
from policyengine_us.variables.gov.states.md.tax.income.exemptions.md_personal_exemptions_count import (
    disqualified_dependents,
)


def filing_status_for_standard_deduction(tax_unit, period, parameters):
    """Use the single deduction if zero-filled income alone implied HoH."""
    status = tax_unit("filing_status", period)
    if period.start.year < 2025 or not has_input_for_period(
        tax_unit.simulation, "dependent_gross_income", period
    ):
        return status
    # IRC 2(b)(1). An unmarried parent needs a qualifying person. Keep
    # explicit statuses and returns with another possible qualifying person.
    person = tax_unit.members
    statuses = status.possible_values
    inferred = (status == statuses.HEAD_OF_HOUSEHOLD) & ~reported(
        tax_unit, "filing_status", period
    )
    blank = ~reported(person, "dependent_gross_income", period)
    over_limit = _earns_too_much(person, period, parameters)
    disqualified = disqualified_dependents(person, period, parameters, over_limit)
    lost = blank & over_limit & disqualified
    remaining = person("is_tax_unit_dependent", period) & ~disqualified
    separated = tax_unit.any(
        person("is_tax_unit_head_or_spouse", period) & person("is_separated", period)
    )
    single = inferred & tax_unit.any(lost) & ~tax_unit.any(remaining) & ~separated
    return statuses.encode(where(single, statuses.SINGLE, status.decode()))


class md_minimum_filing_level(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland minimum filing level"
    unit = USD
    documentation = (
        "The Maryland gross income above which a resident must file a Maryland "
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
        filing_status = filing_status_for_standard_deduction(
            tax_unit, period, parameters
        )
        aged_count = tax_unit("aged_head", period).astype(int) + tax_unit(
            "aged_spouse", period
        ).astype(int)
        level = (
            p.amount[filing_status] + aged_count * p.aged_or_blind.amount[filing_status]
        )
        # § 6012(a) has no standard deduction exception for a married person
        # filing separately, so the amount is the exemption amount: zero. The
        # Comptroller's tables print the single level for that person.
        separate = filing_status == filing_status.possible_values.SEPARATE
        return where(separate, 0, level)
