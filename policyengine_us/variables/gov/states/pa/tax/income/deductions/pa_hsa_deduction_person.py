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
        "https://uscode.house.gov/us/usc/t26/s223/#b_6",
        # Current section 303(a.6)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/1971/0/0002..PDF#page=124",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )

    def formula_2006(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        own = person("health_savings_account_ald_person", period)
        unit = person.tax_unit
        couple = unit.sum(filer) == 2
        entered = filer & (own > 0)
        count = unit.sum(entered)
        total = unit("health_savings_account_ald", period)
        share = person_share_of_tax_unit_amount(
            person,
            period,
            "health_savings_account_ald",
            "health_savings_account_ald_person",
        )
        # One positive entry fixes both shares if at least a cent remains.
        balance = np.round(total.astype(np.float64) - unit.sum(own * entered), 2)
        partial = couple & (count == 1) & (balance >= 0.01)
        share = where(partial, where(entered, own, balance), share)

        # IRC 223(b)(6) excludes a claimable spouse. Leave an ambiguous
        # return-only amount pooled for the Schedule O income limit.
        claimable = person("claimable_as_dependent_on_another_return", period)
        eligible = filer & ~claimable
        sole = couple & (unit.sum(eligible) == 1) & eligible
        return where(filer & (count > 0), share, where(sole, total, 0))
