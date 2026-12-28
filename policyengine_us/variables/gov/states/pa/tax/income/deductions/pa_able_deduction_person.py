from policyengine_us.model_api import *


class pa_able_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania ABLE deduction before the income limit"
    documentation = (
        "The input does not identify the state program or beneficiaries. "
        "We assume contributions went to Pennsylvania ABLE accounts and "
        "satisfy the account limits. The contributor limit covers all accounts."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        # Section 304.2(b)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/2017/0/0043..PDF#page=9",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxtypes/pit/documents/pa_able_qa.pdf#page=1",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )

    def formula_2017(person, period, parameters):
        p = parameters(period).gov.states.pa.tax.income.deductions
        contributions = person("able_contributions_person", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        return where(filer, min_(contributions, p.able_cap), 0)
