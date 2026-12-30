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
    observation under the same period. Supply the same combined amount for
    both spouses and a value for every person in the simulation for each
    reported month. Omitted entries default to zero. An explicit annual SSI
    resource total is treated as liquid savings when components are absent. A
    zero balance for the whole year does not replace that total unless the bank
    account, stock and bond balances are all entered.
    """
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3174-AA.html",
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
        if has_input_for_period(
            person.simulation, "ssi_countable_resources", period.this_year
        ):
            marker = "me_msp_liquid_asset_component_reported"
            supplied = person(marker, period.this_year) | person(
                marker, period.start.period(YEAR)
            )
            savings = where(
                supplied | (savings > 0),
                savings,
                max_(person("ssi_countable_resources", period.this_year), 0),
            )
        # Remove vouchered funds before applying the savings exclusion. A
        # couple receives one exclusion across both spouses.
        savings = savings - np.clip(
            person("me_msp_vouchered_savings", period), 0, savings
        )
        spouse = _ssi_spouse_index(person, period.this_year)
        savings = savings + msp_spouse_value(savings, spouse)
        p = parameters(period).gov.states.me.dhhs.medicaid.savings_exclusion
        # 22 M.R.S. § 3174-AA(2) uses household size for this exclusion,
        # while the liquid asset ceiling separately tests couple status.
        multiple = person.household.nb_persons() > 1
        return max_(savings - where(multiple, p.couple, p.individual), 0)
