from policyengine_us.model_api import *


class mt_military_retirement_montana_source_wage_income_override(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana source wage income for the working military retiree exemption, if entered"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The return's Montana source wage income, which caps a working "
        "retiree's exemption under MCA 15-30-2120(8). It counts wages for "
        "services performed in Montana and net income from a trade, "
        "business, profession, occupation or farm carried on in Montana, "
        "each source at least zero, and ARM 42.15.1501(2) leaves out income "
        "from a passive activity (26 U.S.C. 469(c)). Without a nonnegative "
        "entry for that tax year, PolicyEngine estimates the cap from the "
        "head's and spouse's wages, Schedule C income, nonpassive "
        "partnership, S corporation and qualifying rental business income, "
        "and Schedule F income. It uses any current-year Montana wage, "
        "passive Schedule C and active Montana rental entries and floors "
        "each combined source at zero. If a filer worked solely outside Montana, "
        "enter zero in that filer’s Montana wages. Enter zero here if the return "
        "has no qualifying wages, business income or farm income in Montana. "
        "Enter the statutory amount here when other adjustments are needed, "
        "for example for out-of-state "
        "business income, passive farm income, or part-year sourcing. "
        "The estimate can differ from Form WMRE Part II line 6. "
        "A negative amount, including the default of -1, means no entry."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3",
        # PDF pages 1, 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
    defined_for = StateCode.MT
    default_value = -1
