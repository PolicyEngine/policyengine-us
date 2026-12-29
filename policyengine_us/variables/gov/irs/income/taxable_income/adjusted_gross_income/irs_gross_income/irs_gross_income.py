from policyengine_us.model_api import *


class irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income"
    unit = USD
    documentation = "Gross income, as defined in the Internal Revenue Code."
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s61/",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.irs.gross_income.sources
        # Add in 64 bits. Each addition in 32 bits can round by a fraction of a
        # cent, and gross income is compared with filing levels to the cent.
        total = np.zeros(person.count, dtype=np.float64)
        # A minor filing alone has no inferred adult head. Their wages
        # belong on this return even if another return can claim them.
        sole_minor = (person.tax_unit.nb_persons() == 1) & person("is_child", period)
        filer = ~person("is_tax_unit_dependent", period) | sole_minor
        for source in sources:
            # Add positive values only - losses are deducted later.
            total += filer * max_(0, add(person, period, [source]))
        # Live-in Medicaid waiver pay stays in employment income but is
        # excluded as difficulty of care payments (IRS Notice 2014-7, IRC
        # 131; Schedule 1 line 8s).
        excluded = person("excluded_medicaid_waiver_payments", period)
        return total - filer * excluded
