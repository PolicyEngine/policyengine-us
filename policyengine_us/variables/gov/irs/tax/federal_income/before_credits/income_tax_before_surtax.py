from policyengine_us.model_api import *


class income_tax_before_surtax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Income tax before credits and surtaxes"
    unit = USD
    documentation = (
        "Regular tax including Form 8621 line 16e (IRC 1291), plus the "
        "alternative minimum tax, before credits. "
        "Contributed reforms that change the tax itself override this "
        "variable (the CBO itemized deduction value cap adds its add-on here, "
        "after the AMT), and reforms that add a surtax on top (the CRFB AGI "
        "surtax, the Working Americans' Tax Cut Act) read it, so they compose."
    )

    adds = [
        "regular_tax_before_credits",
        "pfic_deferred_tax",
        "alternative_minimum_tax",
    ]
