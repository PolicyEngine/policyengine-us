from policyengine_us.model_api import *


class rental_income_without_material_participation(Variable):
    value_type = float
    entity = Person
    label = "Rental income without material participation"
    unit = USD
    documentation = (
        "The part of rental_income from rentals in which the taxpayer does not "
        "materially participate within the meaning of section 469(h). The "
        "section 199A(i) minimum deduction leaves it out. This is not the same "
        "as passive rental income: section 469(c)(2) makes most rentals passive "
        "even when the owner materially participates, and rent from those "
        "rentals does not belong here. A spouse's participation counts as the "
        "taxpayer's. Enter income as a positive amount and a loss as a negative "
        "amount. The default is zero, so all rental income counts as active "
        "unless an amount is entered. This classifies income already counted in "
        "rental_income and does not represent additional income."
    )
    definition_period = YEAR
    default_value = 0
    # The same index as rental_income, so that the share stays the same when
    # amounts are projected to a later year.
    uprating = "calibration.gov.irs.soi.rental_income_per_capita"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#i_2_B",
        "https://www.law.cornell.edu/uscode/text/26/469#h",
        "https://www.law.cornell.edu/cfr/text/26/1.469-5T",
    )
