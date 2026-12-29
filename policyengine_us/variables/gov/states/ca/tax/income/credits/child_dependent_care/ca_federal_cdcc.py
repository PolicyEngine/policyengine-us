from policyengine_us.model_api import *


class ca_federal_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Child and Dependent Care Expenses Credit replicated to include California limitations"
    unit = USD
    reference = "https://www.ftb.ca.gov/about-ftb/data-reports-plans/Summary-of-Federal-Income-Tax-Changes/index.html#PL-117-2-9631"
    definition_period = YEAR
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        # California conforms to the pre-ARPA IRC 21(e)(2) joint-return
        # requirement and its 21(e)(4) separated-taxpayer exception
        # (FTB 3506 instructions, Section E).
        eligible = ca_cdcc_filing_status_eligible(tax_unit, period)
        relevant_expenses = tax_unit("ca_cdcc_relevant_expenses", period)
        credit_rate = tax_unit("ca_cdcc_rate", period)

        return eligible * relevant_expenses * credit_rate


def ca_cdcc_filing_status_eligible(tax_unit, period):
    federal_eligible = tax_unit("cdcc_filing_status_eligible", period)
    federal = tax_unit("filing_status", period)
    california = tax_unit("ca_filing_status", period)
    ca_only_separate = (california == california.possible_values.SEPARATE) & (
        federal != federal.possible_values.SEPARATE
    )
    # The federal exception requires federal SEPARATE. For a California-only
    # separate return, honor a supplied exception or apply the same proxies
    # for living apart and maintaining a home for a qualifying person.
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
    apart = tax_unit.any(filer & person("is_separated", period))
    qualifying_other = tax_unit.any(~filer & person("is_cdcc_eligible", period))
    exception = tax_unit("cdcc_treated_as_unmarried", period) | (
        apart & qualifying_other
    )
    return where(ca_only_separate, exception, federal_eligible)
