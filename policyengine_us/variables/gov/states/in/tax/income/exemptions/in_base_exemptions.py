from policyengine_us.model_api import *


class in_base_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana base exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-1-3.5",  # (a)(3)-(4)
        "https://www.in.gov/dor/files/ib117.pdf#page=2",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.exemptions
        # Once one return enters its size, Core reads zero for the others
        # (policyengine-core#810).
        entered_size = tax_unit("tax_unit_size", period)
        size = where(entered_size > 0, entered_size, tax_unit.nb_persons())
        dependents = tax_unit("tax_unit_dependents", period)
        # The dependent taxpayer test allows the filers' own exemptions.
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        exemption_count = max_(size - dependents * filer_is_dependent, 0)
        return exemption_count * p.base.amount
