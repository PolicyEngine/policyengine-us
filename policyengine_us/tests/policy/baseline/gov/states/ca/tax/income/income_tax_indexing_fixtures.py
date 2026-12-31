from policyengine_core.parameters import ParameterNode
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)
from policyengine_core.periods import period
from policyengine_us.model_api import Reform, TaxUnit, Variable, YEAR


class ca_published_income_tax_indexing(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Published California income tax indexing rate"

    def formula(tax_unit, period, parameters):
        income = parameters(period).gov.states.ca.tax.income
        return tax_unit.filled_array(getattr(income, "indexing", -1))


class check_ca_published_income_tax_indexing(Reform):
    def apply(self):
        self.add_variable(ca_published_income_tax_indexing)


def set_exemption_with_sparse_cpi(parameters):
    synthetic_ca = {
        "cpi": {"values": {"2025-01-01": 100, "2026-01-01": 103}},
        "tax": {
            "income": {
                "indexing": {
                    "values": {"2026-01-01": 0.034, "2027-01-01": 0.030},
                    "metadata": {"rate_rounding": 0.001},
                },
                "amount": {
                    "values": {"2025-01-01": 1_000},
                    "metadata": {
                        "calculated": {
                            "function": (
                                "policyengine_us.parameter_calculations."
                                "california_income_tax:grow_with_california_indexing"
                            ),
                            "inputs": [
                                "gov.states.ca.tax.income.indexing",
                                "gov.states.ca.cpi",
                            ],
                            "arguments": {"interval": 1},
                        }
                    },
                },
            }
        },
    }
    # A file in this package, so the tree may name this package's function.
    synthetic = ParameterNode(
        "", data={"gov": {"states": {"ca": synthetic_ca}}}, file_path=__file__
    )
    uprate_parameters(synthetic)
    projected = synthetic.gov.states.ca.tax.income.amount
    personal_credit = parameters.gov.states.ca.tax.income.exemptions.amount
    for year in ("2026", "2027"):
        personal_credit.update(period=period(year), value=projected(f"{year}-01-01"))
    return parameters


class use_ca_indexing_with_sparse_cpi(Reform):
    def apply(self):
        self.modify_parameters(set_exemption_with_sparse_cpi)
