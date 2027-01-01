from policyengine_us.model_api import *


class in_nonpublic_school_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana nonpublic school expenditures deduction"
    definition_period = YEAR
    unit = USD
    reference = (
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-2-22",  # (d)(1)
        # Information Bulletin 107: the child must qualify as the taxpayer's
        # dependent under IRC 152.
        "https://www.in.gov/dor/files/ib107.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.deductions.nonpublic_school
        # IC 6-3-2-22 limits the deduction to the taxpayer's dependent
        # children. School attendance proxies qualifying education expenses.
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period) & ~person(
            "in_is_listed_separate_spouse", period
        )
        attends_nonpublic_school = person("is_in_k12_nonpublic_school", period)
        children = tax_unit.sum(dependent & attends_nonpublic_school)
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        return where(filer_is_dependent, 0, children) * p.amount
