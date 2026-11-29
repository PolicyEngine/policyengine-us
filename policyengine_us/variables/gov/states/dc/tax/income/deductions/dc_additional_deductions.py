from policyengine_us.model_api import *


class dc_additional_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC additional deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        # D.C. Law 26-189, sec. 7112(e): new D.C. Code 47-1803.04(e)(3) to (6).
        "https://code.dccouncil.gov/us/dc/council/laws/26-189#%C2%A77112(e)",
    )
    defined_for = StateCode.DC

    def formula(tax_unit, period, parameters):
        # D.C. Code 47-1803.04(e)(3) to (6) allow, from 2026, the federal
        # deductions for qualified tips (IRC 224), qualified overtime
        # compensation (IRC 225), personal car loan interest (IRC 163(h)(4))
        # and the enhanced senior deduction (IRC 151(d)(5)(C)), each in the
        # amount allowed under its federal section, in computing the net
        # income of any individual, so with either the standard deduction or
        # itemized deductions. DC sets no end date of its own, so a listed
        # deduction counts only when the federal taxable income list for the
        # filer's election takes it: none after 2028 under current federal
        # law, and any that a reform extends.
        p = parameters(period)
        sources = p.gov.states.dc.tax.income.deductions.additional.sources
        total = tax_unit.empty_array()
        if not sources:
            return total

        federal = p.gov.irs.deductions
        itemizes = tax_unit("tax_unit_itemizes", period)
        for deduction in sources:
            allowed_federally = where(
                itemizes,
                deduction in federal.deductions_if_itemizing,
                deduction in federal.deductions_if_not_itemizing,
            )
            # Expired deductions may no longer have the parameters they need.
            if allowed_federally.any():
                total += where(allowed_federally, tax_unit(deduction, period), 0)
        return total
