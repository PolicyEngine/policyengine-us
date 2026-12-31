from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.tax_unit._spouse_may_be_dependent import (
    spouse_may_be_dependent,
)


class ma_income_tax_exemption_threshold(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA income tax exemption threshold"
    unit = USD
    documentation = (
        "MA AGI threshold below which an individual is exempt from State income tax."
    )
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section5"
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("ma_filing_status", period)
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # Another return's entry can hide this marriage (policyengine-core#810).
        # Keep the original dependent addition when the listed spouse contradicts
        # the filing status, or when the spouse may read as a dependent.
        status = filing_status.possible_values
        married = (filing_status == status.JOINT) | (filing_status == status.SEPARATE)
        hidden_marriage = (
            tax_unit.any(tax_unit.members("is_tax_unit_spouse", period)) & ~married
        ) | spouse_may_be_dependent(tax_unit, period)
        tax = parameters(period).gov.states.ma.tax.income
        exempt_status = tax.exempt_status.limit
        base = exempt_status.base[filing_status]
        # Before 2021 the model has no base amount. Keep the dependent addition
        # then, so that a limit without its base doesn't fall further.
        dependents = where(
            filer_is_dependent & ~hidden_marriage & (base > 0),
            0,
            tax_unit("tax_unit_dependents", period),
        )
        personal_exemptions_added = (
            exempt_status.personal_exemption_added[filing_status]
            * tax.exemptions.personal[filing_status]
        )
        # The No Tax Status worksheet adds the per-dependent amount only for
        # head of household and married filing jointly.
        dependent_exemptions_added = (
            exempt_status.dependent_exemption_added[filing_status]
            * dependents
            * tax.exemptions.dependent
        )
        return base + dependent_exemptions_added + personal_exemptions_added
