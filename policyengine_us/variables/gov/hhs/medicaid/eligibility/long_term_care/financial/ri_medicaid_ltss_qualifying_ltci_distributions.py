from policyengine_us.model_api import *


class ri_medicaid_ltss_qualifying_ltci_distributions(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island qualifying long-term care insurance distributions"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly distributions from a qualifying licensed/certified or "
        "Qualified Long-Term Care Insurance Partnership (QLTCIP) policy used "
        "to pay for long-term services and supports, excluded from income "
        "in Rhode Island's state SSI-method medically needy calculation under "
        "210-RICR-50-00-6 § 6.4(F). Under federal statute-first "
        "(42 U.S.C. § 1396b(f)(4)(C), 20 CFR § 416.1103(a)(5), and SSA POMS "
        "SI 00815.050 D.2.c.1), unrestricted flat-rate/per-diem LTCI "
        "distributions remain countable in the federal 300% gross special "
        "income cap (use medicaid_ltss_excluded_non_income for federal "
        "medical-care reimbursements excluded under 20 CFR § 416.1103(a)(5)). "
        "A monthly formula resets this input to 0 in unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-6"

    def formula(person, period, parameters):
        return 0
