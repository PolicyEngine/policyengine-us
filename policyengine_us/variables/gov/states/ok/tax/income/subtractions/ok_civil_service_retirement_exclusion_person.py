from policyengine_us.model_api import *


class ok_civil_service_retirement_exclusion_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma federal civil service retirement in lieu of Social Security exclusion for each person"
    unit = USD
    definition_period = YEAR
    reference = (
        # 68 O.S. § 2358(E)(18)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        # Schedule 511-A, line A3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=15",
    )
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.ok.tax.income.agi.subtractions.civil_service_retirement
        # Civil Service Retirement System annuities are paid in lieu of Social
        # Security. Only the part included in federal AGI is excluded, and
        # dependents' income is not in the filer's federal AGI.
        csrs_in_agi = min_(
            person("csrs_retirement_pay", period),
            person("taxable_public_pension_income", period),
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return max_(0, csrs_in_agi) * p.rate * head_or_spouse
