from policyengine_us.model_api import *


class or_no_prior_year_tax(Variable):
    value_type = bool
    entity = TaxUnit
    label = "No prior-year Oregon tax liability for the kicker"
    documentation = (
        "Report true if the filer had no Oregon tax liability for the kicker "
        "after the credits in ORS 291.349(5)(e) or filed no prior-year Oregon "
        "return. False or blank keeps the current-year estimate. A direct "
        "prior-year tax amount takes precedence."
    )
    definition_period = YEAR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors291.html"  # ORS 291.349(5)(c), (e)
    defined_for = StateCode.OR
