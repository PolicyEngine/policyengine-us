from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import leaves_living_apart_blank


class ca_federal_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Child and Dependent Care Expenses Credit replicated to include California limitations"
    unit = USD
    reference = (
        "https://www.ftb.ca.gov/about-ftb/data-reports-plans/Summary-of-Federal-Income-Tax-Changes/index.html#PL-117-2-9631",
        "https://www.ftb.ca.gov/forms/2025/2025-3506-instructions.html",
    )
    definition_period = YEAR
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        eligible = tax_unit("cdcc_filing_status_eligible", period)
        # FTB 3506 C and E: a separate California return can have a
        # federal single or head-of-household return. Keep the federal
        # result for unchanged filing statuses.
        status = tax_unit("ca_filing_status", period)
        separate = status == status.possible_values.SEPARATE
        override = separate & (status != tax_unit("filing_status", period))
        if override.any():
            person = tax_unit.members
            resident = person(
                "eitc_child_lived_with_taxpayer_more_than_half_year", period
            )
            qualifying_person = tax_unit.any(
                resident
                & person("is_cdcc_eligible", period)
                & ~person("is_tax_unit_head_or_spouse", period)
            )
            maintains_home = tax_unit("ca_cdcc_paid_over_half_household_costs", period)
            apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
            # As for CalEITC, a blank answer does not establish cohabitation.
            unknown = leaves_living_apart_blank(tax_unit, period)
            exception = (apart | unknown) & maintains_home & qualifying_person
            eligible = eligible & (~override | exception)
        relevant_expenses = tax_unit("ca_cdcc_relevant_expenses", period)
        credit_rate = tax_unit("ca_cdcc_rate", period)

        return eligible * relevant_expenses * credit_rate
