from policyengine_us.model_api import *


class wa_pte_tax_exempt_social_security(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = "Untaxed Social Security for the Washington property tax exemption"
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-120",
    )

    def formula(tax_unit, period, parameters):
        simulation = tax_unit.simulation
        filer_name = "filer_tax_exempt_social_security"
        total_name = "tax_exempt_social_security"
        filer = tax_unit(filer_name, period)
        total = tax_unit(total_name, period)
        filer_entered = has_input_for_period(simulation, filer_name, period)
        total_entered = has_input_for_period(simulation, total_name, period)

        # An input fills other tax units' rows with zeros. Only a single
        # tax unit can report an unambiguous zero. Compare whole cents.
        amount = filer
        if filer_entered:
            if tax_unit.count == 1:
                return filer
            # Recover the usual filer amount for rows filled with zeros.
            gross = tax_unit("tax_unit_social_security_for_taxability", period)
            taxable = tax_unit("tax_unit_taxable_social_security", period)
            amount = gross - taxable

        if total_entered:
            # The total includes dependents' full benefits. WAC 458-16A-120
            # assigns those benefits to the people who received them.
            person = tax_unit.members
            dependent = person("is_tax_unit_dependent", period)
            benefits = tax_unit.sum(dependent * person("social_security", period))
            cents = np.rint(total.astype(float) * 100)
            use_total = (tax_unit.count == 1) | (cents != 0)
            # A total below the dependents' benefits can't include them, so all of it
            # is the filers' own.
            includes_dependents = cents >= np.rint(benefits.astype(float) * 100)
            share = where(includes_dependents, total - benefits, total)
            amount = where(use_total, share, amount)
        if filer_entered:
            return where(np.rint(filer.astype(float) * 100) != 0, filer, amount)
        return amount
