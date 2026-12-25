from policyengine_us.model_api import *


class nj_alimony_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey alimony and separate maintenance deduction"
    unit = USD
    documentation = (
        "Court-ordered alimony and separate maintenance payments the filers "
        "made (NJ-1040 line 32). New Jersey taxes alimony to the recipient "
        "and allows the payer this deduction whatever the date of the "
        "divorce or separation instrument; it did not follow the federal "
        "repeal for instruments executed after 2018. Child support is not "
        "alimony. A dependent's payments go on the dependent's own return."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-2 (L.1976, c.47)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-3-2/",
        # N.J.S.A. 54A:5-1(n): alimony is taxable to the recipient
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # 2021 NJ-1040 instructions, line 32
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=24",
        # 2026 NJ-1040 instructions, line 32
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=26",
        # New Jersey Division of Taxation, Divorcing Your Spouse
        "https://www.nj.gov/treasury/taxation/documents/pdf/guides/Divorcing-Your-Spouse.pdf#page=3",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:3-2: "There shall be allowed as a deduction amounts
        # includible under section 54A:5-1(n) with respect to payments
        # included as income in the return of a former spouse or of a spouse
        # receiving separate maintenance pursuant to a court decree".
        return tax_unit_non_dep_add(tax_unit, period, ["alimony_expense"])
