from policyengine_us.model_api import *


def section_86_share(tax_unit, period, benefits_variable):
    """Share of the head's and spouse's section 86 benefits that one kind of
    benefit makes up. Section 86 figures a single taxable amount on title II
    and tier 1 railroad benefits together; each kind carries its share."""
    # Positive sources carry taxable income. Net repayments reduce the
    # combined inclusion before it is allocated.
    title_ii = tax_unit("tax_unit_social_security_for_taxability", period)
    railroad = max_(
        0,
        tax_unit(
            "tax_unit_railroad_social_security_equivalent_benefits_for_taxability",
            period,
        ),
    )
    benefits = max_(0, tax_unit(benefits_variable, period))
    total = title_ii + railroad
    return np.divide(benefits, total, out=np.zeros_like(total), where=total > 0)


class tax_unit_taxable_social_security(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Taxable Social Security benefits"
    documentation = (
        "Title II Social Security (OASDI) benefits included in AGI: the title "
        "II share of tax_unit_taxable_section_86_benefits. Tier 1 railroad "
        "retirement benefits carry the rest, in "
        "tax_unit_taxable_railroad_social_security_equivalent_benefits."
    )
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.law.cornell.edu/uscode/text/26/86#d_1",
    )

    def formula(tax_unit, period, parameters):
        taxable = tax_unit("tax_unit_taxable_section_86_benefits", period)
        share = section_86_share(
            tax_unit, period, "tax_unit_social_security_for_taxability"
        )
        return taxable * share
