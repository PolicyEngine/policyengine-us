from policyengine_us.model_api import *


class nj_ctc_qualifying_children(Variable):
    value_type = int
    entity = TaxUnit
    label = "New Jersey child tax credit qualifying children"
    unit = "child"
    definition_period = YEAR
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53634/53687",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=46",
        "https://uscode.house.gov/us/usc/t26/s152/",
        # PDF pages 11-12.
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.ctc
        # New Jersey counts children who qualify for the dependent
        # exemption under N.J.S.A. 54A:3-1.
        # Under IRC 152(b)(1), a filer cannot claim dependents if someone
        # else can claim them or their spouse on a joint return.
        # A filer can still claim dependents when the other taxpayer files
        # only to claim a refund of withheld or estimated tax.
        person = tax_unit.members
        age_eligible = person("age", period) < p.age_limit
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependent = person("is_tax_unit_dependent", period) & ~filer_is_dependent
        return tax_unit.sum(age_eligible & dependent)
