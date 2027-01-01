from policyengine_us.model_api import *


class snap_earned_rental_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Net rental income treated as SNAP earnings"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=28",
    )

    def formula_2009_01_01(person, period, parameters):
        threshold = parameters(period).gov.usda.snap.income.rental_management_hours
        hours = person("rental_management_hours_per_week", period)
        rent = max_(person("rental_income", period), 0)
        managed = person("managed_rental_income", period)
        # Another household's earlier-year entry can uprate a blank from
        # -1 to about -1.03. Keep that range blank but count larger losses as zero.
        blank = (managed < 0) & (managed > -2)
        amount = where(blank, rent, clip(managed, 0, rent))
        return where(hours >= threshold, amount, 0)
