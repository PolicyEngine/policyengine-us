from policyengine_us.model_api import *


class pa_philadelphia_wage_tax_person(Variable):
    value_type = float
    entity = Person
    label = "Philadelphia wage tax for each person"
    documentation = (
        "Philadelphia employee wage or earnings tax on the person's own "
        "taxable wages, at the rate for the person's resident status. "
        "A calendar year averages the rates before and after July 1."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.phila.gov/services/payments-assistance-taxes/taxes/"
        "business-taxes/business-taxes-by-type/wage-tax-employers/",
        "https://www.phila.gov/departments/department-of-revenue/"
        "forms-documents/regulations-rulings/tax-rate-history/",
    )

    def formula(person, period, parameters):
        taxable_wages = person("pa_philadelphia_wage_tax_taxable_wages", period)
        if not np.any(taxable_wages):
            return 0

        # The city changes its rates on July 1. Yearly wages don't say in
        # which months they were paid, so they count as paid evenly, and the
        # year's rate is the average of its months' rates.
        months = [
            parameters(month).gov.local.pa.philadelphia.tax.income
            for month in period.get_subperiods(MONTH)
        ]

        def average_rate(name):
            return np.mean([getattr(p, name) for p in months])

        resident = person("pa_philadelphia_wage_tax_resident", period)
        reduced_rate_eligible = person(
            "pa_philadelphia_wage_tax_reduced_rate_eligible", period
        )
        standard_rate = where(
            resident, average_rate("resident_rate"), average_rate("nonresident_rate")
        )
        rate = where(reduced_rate_eligible, average_rate("reduced_rate"), standard_rate)
        return taxable_wages * rate
