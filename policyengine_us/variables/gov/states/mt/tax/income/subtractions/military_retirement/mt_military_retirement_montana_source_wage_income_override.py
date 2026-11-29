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
        "from a passive activity (26 U.S.C. 469(c)). Enter it for a return "
        "with work done, or a business or farm carried on, outside Montana, "
        "or with passive Schedule C or Schedule F income: PolicyEngine has "
        "no input for either. When it is not entered, the exemption counts "
        "all of the head's and spouse's wages, Schedule C income, "
        "partnership and S corporation income other than its passive "
        "subset, and Schedule F income, each at least zero. That is the "
        "statute's amount when all of the work and activity is in Montana "
        "and none of it is passive. The amount can differ from Form WMRE "
        "Part II line 6, since the resident line instructions take "
        "nationwide totals from Form 1040. A negative amount, such as the "
        "default of -1, means not entered."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-42.15.1501",
        # PDF pages 1, 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
    defined_for = StateCode.MT
    default_value = -1
