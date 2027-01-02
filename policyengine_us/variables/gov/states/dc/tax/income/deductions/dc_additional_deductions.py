from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.tax.income.deductions.dc_deduction_joint import (
    dc_itemizes,
)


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
        # Section 47-1803.04(d)(6)-(9) denies all four before 2026.
        return tax_unit.empty_array()

    def formula_2026(tax_unit, period, parameters):
        # Candidate: us-dc:additional-deductions-standard-deduction-filers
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
        federal = p.gov.irs.deductions
        itemizes = None
        for deduction in sources:
            itemized = deduction in federal.deductions_if_itemizing
            standard = deduction in federal.deductions_if_not_itemizing
            if itemized and standard:
                total += tax_unit(deduction, period)
            elif itemized or standard:
                # Only an asymmetric reform needs the corrected election.
                if itemizes is None:
                    itemizes = dc_itemizes(tax_unit, period)
                allowed = itemizes if itemized else ~itemizes
                # Expired deductions may no longer have their parameters.
                if allowed.any():
                    total += where(allowed, tax_unit(deduction, period), 0)
        return total
