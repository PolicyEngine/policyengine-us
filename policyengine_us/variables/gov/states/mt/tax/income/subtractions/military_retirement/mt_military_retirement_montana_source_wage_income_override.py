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
        "head's and spouse's wages, Schedule C income, partnership and S "
        "corporation income less its reported passive portion, and Schedule "
        "F income. PolicyEngine floors each combined source at zero. Enter "
        "the statutory amount whenever the estimate counts income that "
        "does not qualify, such as wages for work outside Montana or passive "
        "Schedule C or F income, or omits qualifying income. For example, "
        "the estimate omits net income from a Montana rental business in "
        "which a real estate professional materially participates. The "
        "estimate can differ from Form WMRE Part II line 6. A negative "
        "amount, including the default of -1, means no entry."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-42.15.1501",
        # PDF pages 1, 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
    defined_for = StateCode.MT
    default_value = -1
