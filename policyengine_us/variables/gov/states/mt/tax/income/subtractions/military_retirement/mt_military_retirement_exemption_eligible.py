from policyengine_us.model_api import *


class mt_military_retirement_exemption_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the residency and timing conditions of the Montana military retirement exemption"
    definition_period = YEAR
    default_value = True
    documentation = (
        "MCA 15-30-2120(9): the retiree or survivor became a Montana resident "
        "after June 30, 2023 (on or after that date for tax years from 2026, "
        "under 2025 Mont. Laws ch. 586), or was a Montana resident before the "
        "military retirement pay or survivor benefits began and has remained "
        "one. The filer must claim the exemption during the five consecutive "
        "years starting when they first qualify. A filer who claimed it and "
        "then moved out of Montana can no longer claim it. Enter the year "
        "of that move in mt_military_retirement_exemption_nonresident_year_after_claim. "
        "Set this input to false for each tax year in which neither payment "
        "stream qualifies. If only one stream qualifies, enter zero in the "
        "qualifying pay or qualifying survivor benefits input for the other "
        "stream. Keep both streams in the federal income inputs. "
        "Enter mt_military_retirement_exemption_first_year to enforce the "
        "five-year window. When that year is unknown and no annual entry "
        "is supplied, PolicyEngine assumes the filer is eligible."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://archive.legmt.gov/bills/2023/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://archive.legmt.gov/content/Sessions/69th/Contractor_index/CH0586.pdf#page=6",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=2",
    )
    defined_for = StateCode.MT
