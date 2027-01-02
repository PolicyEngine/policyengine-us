from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class pa_philadelphia_wage_tax_person(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Philadelphia wage tax for each person"
    documentation = (
        "Philadelphia employee wage or earnings tax on the person's own "
        "taxable wages, at the rate for the person's resident status. "
        "Allocate taxable wages in proportion to monthly pay when all twelve "
        "amounts match annual employment income in total. Otherwise assume "
        "equal pay across the requested year's months."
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

        months = period.get_subperiods(MONTH)
        # Exclude values carried over from another month. An input array can
        # still contain missing entries (-1) for individual people.
        weights = None
        if all(
            has_input_for_period(person.simulation, "monthly_employment_income", month)
            for month in months
        ):
            pay = np.asarray(
                [person("monthly_employment_income", month) for month in months],
                dtype=np.float64,
            )
            total = pay.sum(axis=0)
            annual = person("employment_income", period).astype(np.float64)
            usable = (
                np.all(pay >= 0, axis=0)
                & np.isfinite(total)
                & (total > 0)
                & (np.rint(total * 100) == np.rint(annual * 100))
            )
            weights = where(usable, pay, 1.0)

        resident = person("pa_philadelphia_wage_tax_resident", period)
        reduced_rate_eligible = person(
            "pa_philadelphia_wage_tax_reduced_rate_eligible", period
        )
        rates = []
        for month in months:
            p = parameters(month).gov.local.pa.philadelphia.tax.income
            standard_rate = where(resident, p.resident_rate, p.nonresident_rate)
            rates.append(where(reduced_rate_eligible, p.reduced_rate, standard_rate))
        return taxable_wages * np.average(rates, axis=0, weights=weights)
