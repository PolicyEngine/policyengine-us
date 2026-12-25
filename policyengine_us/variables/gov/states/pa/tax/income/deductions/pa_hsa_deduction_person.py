from policyengine_us.model_api import *


class pa_hsa_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania HSA deduction before the income limit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        # Act 67 of 2006, section 303(a.6) and applicability provisions
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/0/0067..HTM",
        # Current section 303(a.6)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/1971/0/0002..PDF#page=124",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )

    def formula_2006(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        own = person("health_savings_account_ald_person", period)
        # Leave a return-only deduction pooled for the Schedule O income limit.
        identified = person.tax_unit.sum(own * filer) > 0
        share = person_share_of_tax_unit_amount(
            person,
            period,
            "health_savings_account_ald",
            "health_savings_account_ald_person",
        )
        return where(filer & identified, share, 0)
