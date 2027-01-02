from policyengine_us.model_api import *


class in_base_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana base exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-1-3.5",  # (a)(3)-(4)
        # Information Bulletin 117: the filer's own exemption is allowed "even
        # if the individual can be claimed as a dependent", while dependents
        # follow federal rules.
        "https://www.in.gov/dor/files/ib117.pdf#page=2",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.exemptions
        # Once one return enters its size, Core reads zero for the others
        # (policyengine-core#810).
        entered_size = tax_unit("tax_unit_size", period)
        size = where(entered_size > 0, entered_size, tax_unit.nb_persons())
        dependents = tax_unit("tax_unit_dependents", period)
        # Each filer keeps the $1,000 exemption even when another taxpayer can
        # claim them, but a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has no dependents (IRC
        # 152(b)(1)).
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # Indiana treats the separate-filer spouse allowance as a personal
        # exemption even when the spouse is listed with dependents.
        spouse_allowances = add(tax_unit, period, ["in_is_exempt_separate_spouse"])
        listed = add(tax_unit, period, ["in_is_listed_separate_spouse"])
        exemptions = (
            size
            - listed
            + spouse_allowances
            - filer_is_dependent * (dependents - listed)
        )
        return max_(exemptions, 0) * p.base.amount
