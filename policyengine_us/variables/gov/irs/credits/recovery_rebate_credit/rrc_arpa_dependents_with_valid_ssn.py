from policyengine_us.model_api import *


class rrc_arpa_dependents_with_valid_ssn(Variable):
    # Note: Unlike CARES (6428(g)(1)(C)) and CAA (6428A(g)(3)), ARPA
    # intentionally omits the filer-SSN precondition for dependents per
    # 26 USC 6428B(e)(2)(C). Dependents with SSN count even if no filer has SSN.
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "Count of dependents with valid SSN for ARPA RRC"
    reference = "https://uscode.house.gov/us/usc/t26/s6428B/#e-2-C"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # IRC 6428B(b)(2) counts "the number of dependents of the taxpayer", and
        # under 152(b)(1) a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has none.
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        is_dependent = person("is_tax_unit_dependent", period) & ~dependent_filer
        # IRC 6428B(e)(2)(D) takes any SSN. No input says who has one that is not
        # valid for work, so those dependents are left out.
        has_valid_ssn = person("has_ssn_valid_for_work", period)
        return tax_unit.sum(is_dependent & has_valid_ssn)
