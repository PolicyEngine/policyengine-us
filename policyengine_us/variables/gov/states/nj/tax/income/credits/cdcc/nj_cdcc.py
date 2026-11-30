from policyengine_us.model_api import *


class nj_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey CDCC"
    documentation = "New Jersey Child and Dependent Care Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=44"
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.cdcc

        # Get NJ taxable income
        taxable_income = tax_unit("nj_taxable_income", period)

        # Get federal CDCC
        # New Jersey matches the actual federal credit value
        federal_cdcc = tax_unit("cdcc", period)

        # Calculate NJ CDCC
        rate = p.rate.calc(taxable_income, right=True)

        # Worksheet J limits the credit by the number of qualifying individuals
        # in 2018 through 2020.
        maximum = where(
            tax_unit("nj_cdcc_qualifying_individuals", period) >= 2,
            p.maximum.two_or_more_qualifying_individuals,
            p.maximum.one_qualifying_individual,
        )

        # Calculate total NJ CDCC
        return min_(federal_cdcc * rate, maximum)
