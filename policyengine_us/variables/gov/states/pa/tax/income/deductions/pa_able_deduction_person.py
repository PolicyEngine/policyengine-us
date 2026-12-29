from policyengine_us.model_api import *


class pa_able_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania ABLE deduction before the income limit"
    documentation = (
        "Contributions belong to the payer, so a dependent's contributions "
        "give nobody a deduction on this return. We assume all contributions "
        "went to Pennsylvania ABLE unless pa_able_contributions_to_other_programs "
        "says otherwise. We assume account limits are met and apply the "
        "contributor limit across all accounts."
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
        other = person("pa_able_contributions_to_other_programs", period)
        contributions = max_(0, contributions - max_(0, other))
        filer = person("is_tax_unit_head_or_spouse", period)
        return where(filer, min_(contributions, p.able_cap), 0)
