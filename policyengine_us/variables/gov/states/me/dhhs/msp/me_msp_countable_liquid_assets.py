from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.msp._asset_balance import (
    asset_balance,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class me_msp_countable_liquid_assets(Variable):
    value_type = float
    entity = Person
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Maine MSP assistance unit's lowest countable liquid assets in the month"
    documentation = """
    Use balances observed on the same day for the applicant and co-resident
    spouse. For the historical resource test, a household may report its
    lowest combined countable balance during the month directly. Supply this
    monthly amount for January when it differs from the annual asset record:
    Core stores a January observation on a yearly stock and the calendar-year
    observation under the same period.
    """
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-19-0001_0.pdf#page=22",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-16-4",
    )

    def formula(person, period, parameters):
        # Section 4.47 counts savings and checking accounts, stocks and bonds
        # as savings, so the savings exclusion reaches every liquid asset
        # modeled here, as in Maine Medicaid.
        savings = (
            max_(asset_balance(person, period, "bank_account_assets"), 0)
            + max_(asset_balance(person, period, "stock_assets"), 0)
            + max_(asset_balance(person, period, "bond_assets"), 0)
        )
        # Remove vouchered funds before applying the savings exclusion. A
        # couple receives one exclusion across both spouses.
        savings = savings - np.clip(
            person("me_msp_vouchered_savings", period), 0, savings
        )
        spouse = _ssi_spouse_index(person, period.this_year)
        savings = savings + msp_spouse_value(savings, spouse)
        p = parameters(period).gov.states.me.dhhs.medicaid.savings_exclusion
        return max_(savings - where(spouse >= 0, p.couple, p.individual), 0)
